"""
STM32 Hardware Provider implementing IHardwareProvider using official CMSIS-SVD and NUCLEO definitions.
"""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Any

from ..core.interfaces import IHardwareProvider
from ..core.models import (
    PinDescriptor,
    RegisterDescriptor,
    BitfieldDescriptor,
    PeripheralDescriptor,
    ClockCalculationResult,
    DmaMapping,
    LintViolation,
)


class Stm32Provider(IHardwareProvider):
    """
    Hardware provider for STM32 microcontrollers (specifically STM32F446RE).
    Parses SVD for exact registers and contains reference clock/pinout knowledge.
    """

    _LOCAL_SVD_PATH = Path(__file__).resolve().parent / "STM32F446.svd"
    _CUBE_SVD_PATH = Path(
        r"C:\ST\STM32CubeIDE_2.2.0\STM32CubeIDE\plugins\com.st.stm32cube.ide.mcu.productdb.debug_2.2.500.202605201745\resources\cmsis\STMicroelectronics_CMSIS_SVD\STM32F446.svd"
    )
    DEFAULT_SVD_PATH = _LOCAL_SVD_PATH if _LOCAL_SVD_PATH.exists() else _CUBE_SVD_PATH

    # Bus mapping for STM32F446
    APB1_PERIPHERALS = {
        "TIM2", "TIM3", "TIM4", "TIM5", "TIM6", "TIM7", "TIM12", "TIM13", "TIM14",
        "WWDG", "SPI2", "SPI3", "SPDIFRX", "USART2", "USART3", "UART4", "UART5",
        "I2C1", "I2C2", "I2C3", "FMPI2C1", "CAN1", "CAN2", "CEC", "PWR", "DAC"
    }

    APB2_PERIPHERALS = {
        "TIM1", "TIM8", "USART1", "USART6", "ADC1", "ADC2", "ADC3", "SDIO",
        "SPI1", "SPI4", "SYSCFG", "TIM9", "TIM10", "TIM11", "SAI1", "SAI2"
    }

    # Standard NUCLEO-F446RE Pinout knowledge base
    NUCLEO_PINS = {
        "PA5": {
            "onboard": "NUCLEO Green User LED (LD2) - Active HIGH",
            "afs": {
                "AF01": "TIM2_CH1 / TIM2_ETR",
                "AF05": "SPI1_SCK"
            },
            "warnings": [
                "PA5 is physically connected to onboard Green LED (LD2). Using it as SPI1_SCK will cause the LED to flash."
            ]
        },
        "PC13": {
            "onboard": "NUCLEO Blue User Button (B1) - Active LOW",
            "afs": {
                "GPIO": "Input (Pull-up recommended)",
                "EXTI": "EXTI_Line13"
            },
            "warnings": [
                "PC13 has an onboard RC filter and is shared with tamper detection."
            ]
        },
        "PA2": {
            "onboard": "ST-Link Virtual COM Port (USART2_TX)",
            "afs": {
                "AF07": "USART2_TX",
                "AF01": "TIM2_CH3"
            },
            "warnings": ["Connected to ST-Link debugger for USB VCP printf output."]
        },
        "PA3": {
            "onboard": "ST-Link Virtual COM Port (USART2_RX)",
            "afs": {
                "AF07": "USART2_RX",
                "AF01": "TIM2_CH4"
            },
            "warnings": ["Connected to ST-Link debugger for USB VCP receive."]
        },
        "PA0": {
            "onboard": "Arduino A0 / User GPIO",
            "afs": {
                "AF01": "TIM2_CH1",
                "AF02": "TIM5_CH1",
                "ADC": "ADC123_IN0"
            },
            "warnings": []
        }
    }

    # Standard STM32F446 DMA Request Mappings
    DMA_REQUESTS = {
        "USART1_RX": [DmaMapping("USART1", "RX", "DMA2", stream=2, channel=4), DmaMapping("USART1", "RX", "DMA2", stream=5, channel=4)],
        "USART1_TX": [DmaMapping("USART1", "TX", "DMA2", stream=7, channel=4)],
        "USART2_RX": [DmaMapping("USART2", "RX", "DMA1", stream=5, channel=4)],
        "USART2_TX": [DmaMapping("USART2", "TX", "DMA1", stream=6, channel=4)],
        "SPI1_RX": [DmaMapping("SPI1", "RX", "DMA2", stream=0, channel=3), DmaMapping("SPI1", "RX", "DMA2", stream=2, channel=3)],
        "SPI1_TX": [DmaMapping("SPI1", "TX", "DMA2", stream=3, channel=3), DmaMapping("SPI1", "TX", "DMA2", stream=5, channel=3)],
        "TIM2_CH1": [DmaMapping("TIM2", "CH1", "DMA1", stream=5, channel=3)],
        "TIM2_UP": [DmaMapping("TIM2", "UPDATE", "DMA1", stream=1, channel=3), DmaMapping("TIM2", "UPDATE", "DMA1", stream=7, channel=3)],
    }

    def __init__(self, svd_path: Optional[Path] = None, cache_dir: Optional[Path] = None):
        self._target_name = "STM32F446RE"
        self._svd_path = svd_path or self.DEFAULT_SVD_PATH
        self._cache_dir = cache_dir or Path(__file__).parent / "_cache"
        self._cache_file = self._cache_dir / f"{self._target_name.lower()}_svd.json"
        self._peripherals: Dict[str, PeripheralDescriptor] = {}
        self._load_or_parse_svd()

    @property
    def target_name(self) -> str:
        return self._target_name

    def _load_or_parse_svd(self) -> None:
        """Loads SVD from JSON cache if available; otherwise parses XML and saves cache."""
        if self._cache_file.exists():
            try:
                with open(self._cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for p_name, p_data in data.items():
                    regs = {}
                    for r_name, r_data in p_data.get("registers", {}).items():
                        fields = [BitfieldDescriptor(**bf) for bf in r_data.get("bitfields", [])]
                        regs[r_name] = RegisterDescriptor(
                            name=r_data["name"],
                            offset_hex=r_data["offset_hex"],
                            address_hex=r_data["address_hex"],
                            reset_value_hex=r_data["reset_value_hex"],
                            description=r_data["description"],
                            bitfields=fields
                        )
                    self._peripherals[p_name] = PeripheralDescriptor(
                        name=p_data["name"],
                        base_address_hex=p_data["base_address_hex"],
                        bus_name=p_data["bus_name"],
                        description=p_data["description"],
                        registers=regs
                    )
                return
            except Exception:
                # Corrupted cache fallback
                pass

        # Parse SVD XML directly
        if not self._svd_path.exists():
            return

        tree = ET.parse(self._svd_path)
        root = tree.getroot()
        periphs_el = root.find("peripherals")
        if periphs_el is None:
            return

        cache_dict = {}
        for p_el in periphs_el.findall("peripheral"):
            p_name = p_el.findtext("name", "")
            base_addr = p_el.findtext("baseAddress", "0x0")
            p_desc = p_el.findtext("description", "")
            
            # Determine bus
            if p_name in self.APB1_PERIPHERALS:
                bus = "APB1"
            elif p_name in self.APB2_PERIPHERALS:
                bus = "APB2"
            elif p_name.startswith("GPIO"):
                bus = "AHB1"
            else:
                bus = "AHB"

            regs_el = p_el.find("registers")
            regs_dict = {}
            if regs_el is not None:
                for r_el in regs_el.findall("register"):
                    r_name = r_el.findtext("name", "")
                    offset = r_el.findtext("addressOffset", "0x0")
                    reset_val = r_el.findtext("resetValue", "0x0")
                    r_desc = r_el.findtext("description", "")
                    
                    # Compute absolute address
                    try:
                        abs_addr = hex(int(base_addr, 16) + int(offset, 16))
                    except ValueError:
                        abs_addr = "0x0"

                    fields_list = []
                    fields_el = r_el.find("fields")
                    if fields_el is not None:
                        for f_el in fields_el.findall("field"):
                            f_name = f_el.findtext("name", "")
                            f_offset = int(f_el.findtext("bitOffset", "0"))
                            f_width = int(f_el.findtext("bitWidth", "1"))
                            f_desc = f_el.findtext("description", "")
                            fields_list.append(BitfieldDescriptor(
                                name=f_name,
                                bit_offset=f_offset,
                                bit_width=f_width,
                                description=f_desc
                            ))

                    reg_obj = RegisterDescriptor(
                        name=r_name,
                        offset_hex=offset,
                        address_hex=abs_addr,
                        reset_value_hex=reset_val,
                        description=r_desc,
                        bitfields=fields_list
                    )
                    regs_dict[r_name] = reg_obj

            periph_obj = PeripheralDescriptor(
                name=p_name,
                base_address_hex=base_addr,
                bus_name=bus,
                description=p_desc,
                registers=regs_dict
            )
            self._peripherals[p_name] = periph_obj
            cache_dict[p_name] = periph_obj.to_dict()

        # Resolve derivedFrom peripherals
        for p_el in periphs_el.findall("peripheral"):
            p_name = p_el.findtext("name", "")
            derived_name = p_el.get("derivedFrom")
            if derived_name and derived_name in self._peripherals:
                parent = self._peripherals[derived_name]
                child = self._peripherals[p_name]
                child_base = int(child.base_address_hex, 16)
                new_regs = {}
                for r_name, r in parent.registers.items():
                    offset = int(r.offset_hex, 16)
                    abs_addr = hex(child_base + offset)
                    new_regs[r_name] = RegisterDescriptor(
                        name=r.name,
                        offset_hex=r.offset_hex,
                        address_hex=abs_addr,
                        reset_value_hex=r.reset_value_hex,
                        description=r.description,
                        bitfields=r.bitfields
                    )
                child.registers = new_regs
                cache_dict[p_name] = child.to_dict()

        # Save to disk cache
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            with open(self._cache_file, "w", encoding="utf-8") as f:
                json.dump(cache_dict, f, indent=2)
        except Exception:
            pass

    def get_pin_info(self, pin_name: str) -> PinDescriptor:
        normalized = pin_name.upper().strip()
        data = self.NUCLEO_PINS.get(normalized)
        if data:
            return PinDescriptor(
                pin_name=normalized,
                alternate_functions=data["afs"],
                onboard_circuit=data["onboard"],
                warnings=data["warnings"]
            )
        return PinDescriptor(
            pin_name=normalized,
            alternate_functions={},
            onboard_circuit="General IO Header",
            warnings=["No special onboard circuit mapped."]
        )

    def get_peripheral_info(self, peripheral_name: str) -> PeripheralDescriptor:
        p_name = peripheral_name.upper().strip()
        if p_name in self._peripherals:
            return self._peripherals[p_name]
        raise KeyError(f"Peripheral '{peripheral_name}' not found in STM32F446 SVD.")

    def get_register_info(self, peripheral_name: str, register_name: str) -> RegisterDescriptor:
        p_info = self.get_peripheral_info(peripheral_name)
        r_name = register_name.upper().strip()
        if r_name in p_info.registers:
            return p_info.registers[r_name]
        raise KeyError(f"Register '{register_name}' not found in peripheral '{peripheral_name}'.")

    def calculate_clock(self, peripheral_name: str, target_frequency_hz: float) -> ClockCalculationResult:
        p_name = peripheral_name.upper().strip()
        # Default STM32F446 clock tree assumption: SYSCLK=180MHz, APB1=45MHz (Timer=90MHz), APB2=90MHz (Timer=180MHz)
        # Or standard F4 84MHz timer bus:
        if p_name in self.APB1_PERIPHERALS:
            bus = "APB1"
            timer_clock_hz = 84_000_000.0  # Common 84MHz APB1 timer clock
        elif p_name in self.APB2_PERIPHERALS:
            bus = "APB2"
            timer_clock_hz = 168_000_000.0
        else:
            bus = "SYSCLK"
            timer_clock_hz = 180_000_000.0

        if target_frequency_hz <= 0:
            target_frequency_hz = 1.0

        # Target tick count: Total_ticks = timer_clock_hz / target_frequency_hz
        total_ticks = timer_clock_hz / target_frequency_hz

        # Find best prescaler (1 to 65536) and period (1 to 65536)
        best_psc = 8399
        best_arr = int(total_ticks / (best_psc + 1)) - 1
        if best_arr > 65535 and p_name not in {"TIM2", "TIM5"}:  # 16-bit timers
            best_psc = int(total_ticks / 65536)
            best_arr = int(total_ticks / (best_psc + 1)) - 1

        actual_freq = timer_clock_hz / ((best_psc + 1) * (best_arr + 1))
        error_pct = abs(actual_freq - target_frequency_hz) / target_frequency_hz * 100.0

        return ClockCalculationResult(
            peripheral=p_name,
            source_bus=bus,
            bus_freq_hz=timer_clock_hz,
            prescaler=best_psc,
            period=best_arr,
            actual_freq_hz=round(actual_freq, 4),
            error_percent=round(error_pct, 4)
        )

    def get_dma_mapping(self, peripheral_signal: str) -> List[DmaMapping]:
        sig = peripheral_signal.upper().strip()
        return self.DMA_REQUESTS.get(sig, [])

    def lint_code(self, source_code: str) -> List[LintViolation]:
        """
        Inspects C code for common silent STM32 hardware bugs:
        1. Clock gating missing (e.g. TIM2 used but RCC clock enable missing).
        2. Interrupt without NVIC enable.
        3. Forbidden HAL library usage (bare-metal direct register control enforced).
        """
        violations: List[LintViolation] = []

        # Check for forbidden HAL usage
        if re.search(r"stm32f4xx_hal\.h|HAL_GPIO_|HAL_TIM_|HAL_Init", source_code):
            violations.append(LintViolation(
                severity="ERROR",
                rule_id="NO-HAL-001",
                message="HAL library usage detected. This project strictly mandates direct memory-mapped register control (CMSIS/bare-metal).",
                suggested_fix="Remove HAL headers and use direct volatile register pointers (e.g. #define GPIOA_ODR (*(volatile uint32_t *)...))."
            ))

        # Check for TIM2 usage
        if re.search(r"\bTIM2\b", source_code):
            has_clk = bool(re.search(r"RCC.*TIM2EN|TIM2EN", source_code)) or bool(re.search(r"0x40023840.*1", source_code))
            if not has_clk:
                violations.append(LintViolation(
                    severity="ERROR",
                    rule_id="CLK-001",
                    message="TIM2 is referenced, but RCC_APB1ENR TIM2EN clock enable was not found. "
                            "Accessing TIM2 registers without clock enabled causes silent freeze or HardFault.",
                    suggested_fix="*(volatile uint32_t *)(0x40023800 + 0x40) |= (1 << 0); // RCC_APB1ENR TIM2EN"
                ))

        # Check for GPIOA usage
        if re.search(r"\bGPIOA\b", source_code):
            has_clk = bool(re.search(r"RCC.*GPIOAEN|GPIOAEN", source_code)) or bool(re.search(r"0x40023830.*1", source_code))
            if not has_clk:
                violations.append(LintViolation(
                    severity="ERROR",
                    rule_id="CLK-002",
                    message="GPIOA is referenced, but RCC_AHB1ENR GPIOAEN clock enable was not found.",
                    suggested_fix="*(volatile uint32_t *)(0x40023800 + 0x30) |= (1 << 0); // RCC_AHB1ENR GPIOAEN"
                ))

        # Check for Interrupt handler without NVIC Enable
        if re.search(r"\bTIM2_IRQHandler\b", source_code):
            if not re.search(r"NVIC|0xE000E100", source_code):
                violations.append(LintViolation(
                    severity="WARNING",
                    rule_id="NVIC-001",
                    message="TIM2 interrupt handler is defined, but NVIC enable register was not configured.",
                    suggested_fix="*(volatile uint32_t *)(0xE000E100 + 0x00) |= (1 << 28); // NVIC_ISER0 for TIM2"
                ))

        return violations
