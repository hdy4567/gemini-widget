"""
Agent Bridge connecting Local Ollama Qwen 2.5 Coder with Hardware Tools.
Implements the Autonomous Inspect -> Code -> Lint -> Self-Heal loop.
"""

import json
import os
import re
import subprocess
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, Any, List, Optional

from .core.interfaces import IHardwareProvider, IModelProvider
from .core.models import LintViolation
from .providers.stm32_provider import Stm32Provider


class OllamaModelProvider(IModelProvider):
    """Local Ollama client implementing IModelProvider."""

    def __init__(self, model_name: str = "qwen2.5-coder:7b", host: str = "http://127.0.0.1:11434"):
        self._model_name = model_name
        self._host = host
        self._ensure_server_running()

    @property
    def model_name(self) -> str:
        return self._model_name

    def _ensure_server_running(self) -> None:
        """Verifies Ollama server is responding; starts it if inactive."""
        url = f"{self._host}/api/tags"
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            pass

        # Try to launch ollama serve
        ollama_exe = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
        if ollama_exe.exists():
            subprocess.Popen(
                [str(ollama_exe), "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            # Wait up to 10 seconds for server to boot
            for _ in range(10):
                time.sleep(1)
                try:
                    req = urllib.request.Request(url, method="GET")
                    with urllib.request.urlopen(req, timeout=2) as resp:
                        if resp.status == 200:
                            return
                except Exception:
                    continue

    def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        payload = {
            "model": self._model_name,
            "prompt": prompt,
            "stream": False,
        }
        if system_prompt:
            payload["system"] = system_prompt

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self._host}/api/generate",
            data=data,
            headers={"Content-Type": "application/json; charset=utf-8"}
        )
        with urllib.request.urlopen(req, timeout=180) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result.get("response", "")

    def query_with_hardware_context(self, prompt: str, hardware_context: Dict[str, Any]) -> str:
        system = (
            "You are an expert embedded firmware engineer with 15 years of experience.\n"
            "You MUST follow the deterministic hardware facts below provided by the chip SVD and pinout catalog.\n"
            "Do NOT hallucinate register addresses, bit positions, or clock frequencies.\n\n"
            "### STRICT ARCHITECTURAL RULE ###\n"
            "1. Do NOT use external HAL libraries (NO #include \"stm32f4xx_hal.h\", NO HAL_Init, NO HAL_GPIO_*).\n"
            "2. ALWAYS write 100% standalone bare-metal C code using direct memory-mapped register manipulation.\n"
            "3. Define all required registers explicitly using the provided SVD base addresses and offsets:\n"
            "   Example: #define GPIOA_MODER (*(volatile uint32_t *)(0x40020000UL + 0x00UL))\n"
            "4. Always enable peripheral clocks via direct RCC registers (RCC_AHB1ENR, RCC_APB1ENR) before configuring.\n"
            "5. If using interrupts, configure NVIC registers directly or provide standalone ISR functions.\n\n"
            "### DETERMINISTIC HARDWARE FACTS ###\n"
            f"{json.dumps(hardware_context, indent=2, ensure_ascii=False)}\n\n"
            "### REQUIREMENTS ###\n"
            "1. Output complete, compilable, clean C code that requires ZERO external header files except <stdint.h>.\n"
            "2. Match GPIO pins with exact alternate function bit values in AFR registers.\n"
            "3. Write self-contained, high-performance bare-metal firmware."
        )
        return self.generate(prompt=prompt, system_prompt=system)


class AutonomousFirmwareAgent:
    """
    Coordinates the autonomous Tool-Inspection -> Generation -> Hardware Lint -> Self-Repair cycle.
    """

    def __init__(self, hw_provider: Optional[IHardwareProvider] = None, model_provider: Optional[IModelProvider] = None):
        self.hw = hw_provider or Stm32Provider()
        self.model = model_provider or OllamaModelProvider()

    def inspect_hardware_context(self, prompt: str) -> Dict[str, Any]:
        """Automatically calls pincat, clkcat, and regcat based on prompt tokens."""
        context = {
            "target": self.hw.target_name,
            "pins": {},
            "peripherals": {},
            "clock_calculations": {},
        }

        # 1. Detect pins (e.g. PA5, PC13, PB0)
        found_pins = set(re.findall(r"\b(P[A-I]\d{1,2})\b", prompt, re.IGNORECASE))
        for pin in found_pins:
            p_desc = self.hw.get_pin_info(pin)
            context["pins"][pin.upper()] = p_desc.to_dict()

        # 2. Detect timers and communication peripherals (e.g. TIM2, USART1, SPI1)
        found_periphs = set(re.findall(r"\b(TIM\d{1,2}|USART\d|UART\d|SPI\d|I2C\d|ADC\d)\b", prompt, re.IGNORECASE))
        for periph in found_periphs:
            p_upper = periph.upper()
            try:
                p_desc = self.hw.get_peripheral_info(p_upper)
                context["peripherals"][p_upper] = {
                    "base_address": p_desc.base_address_hex,
                    "bus": p_desc.bus_name,
                    "sample_registers": list(p_desc.registers.keys())[:8]
                }
            except KeyError:
                pass

            # Detect frequency request (e.g. "1초", "1Hz", "100ms")
            target_freq = 1.0
            if "1초" in prompt or "1s" in prompt.lower() or "1hz" in prompt.lower():
                target_freq = 1.0
            elif "100ms" in prompt.lower() or "10hz" in prompt.lower():
                target_freq = 10.0

            if p_upper.startswith("TIM"):
                clk_calc = self.hw.calculate_clock(p_upper, target_freq)
                context["clock_calculations"][p_upper] = clk_calc.to_dict()

        return context

    def run_autonomous_loop(self, user_prompt: str, max_healing_attempts: int = 2) -> Dict[str, Any]:
        """
        Executes the full autonomous engineering loop:
        1. Tool inspection (pincat/clkcat)
        2. Prompt generation
        3. Code synthesis
        4. Hardware linting (hwlint)
        5. Self-repair loop if violations exist
        """
        # Step 1: Inspect hardware facts
        hw_facts = self.inspect_hardware_context(user_prompt)

        # Step 2 & 3: Generate code with facts
        code = self.model.query_with_hardware_context(user_prompt, hw_facts)

        # Step 4: Hardware Linting
        violations = self.hw.lint_code(code)
        attempts = 0

        # Step 5: Self-healing loop
        healing_history = []
        while violations and attempts < max_healing_attempts:
            attempts += 1
            healing_history.append([v.to_dict() for v in violations])

            # Ask model to fix the exact hardware errors
            fix_prompt = (
                "Your previous C code failed hardware static linting with the following issues:\n"
                f"{json.dumps([v.to_dict() for v in violations], indent=2)}\n\n"
                "Please rewrite the C code fixing ALL the violations listed above.\n"
                "REMINDER: Maintain 100% standalone bare-metal C code using direct register manipulation. Absolutely NO HAL libraries."
            )
            code = self.model.generate(
                prompt=fix_prompt,
                system_prompt=(
                    "You are an expert embedded firmware engineer with 15 years of experience.\n"
                    "STRICT RULE: Do NOT use HAL libraries. Write standalone bare-metal C code using direct memory-mapped register manipulation only.\n"
                    "Fix all hardware violations while preserving complete standalone compilation."
                )
            )
            violations = self.hw.lint_code(code)

        return {
            "status": "PASSED" if not violations else "WARNING",
            "healing_attempts": attempts,
            "violations_remaining": [v.to_dict() for v in violations],
            "hardware_facts_used": hw_facts,
            "generated_code": code
        }


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Autonomous Firmware Agent")
    parser.add_argument("prompt", help="Natural language requirement (e.g. 'PA5 LED 1초마다 TIM2 인터럽트 토글')")
    args = parser.parse_args()

    agent = AutonomousFirmwareAgent()
    print("\n[1/3] Gathering hardware facts via SVD and pinout tools...")
    facts = agent.inspect_hardware_context(args.prompt)
    print(f"  - Detected Pins: {list(facts['pins'].keys())}")
    print(f"  - Detected Peripherals: {list(facts['peripherals'].keys())}")

    print("\n[2/3] Calling Qwen 2.5 Coder with verified hardware ground truth...")
    result = agent.run_autonomous_loop(args.prompt)

    print(f"\n[3/3] Hardware Lint Status: {result['status']} (Healing attempts: {result['healing_attempts']})")
    print("\n================ FINAL GENERATED C CODE ================")
    print(result["generated_code"])
    print("========================================================\n")


if __name__ == "__main__":
    main()
