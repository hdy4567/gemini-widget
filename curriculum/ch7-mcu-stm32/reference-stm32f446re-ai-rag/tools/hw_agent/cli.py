"""
Unified CLI Toolkit for Embedded Hardware Inspection and Linting.
Used by both human developers and autonomous AI coding agents.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

# Ensure tools package is in path
current_dir = Path(__file__).resolve().parent
workspace_root = current_dir.parent.parent
if str(workspace_root) not in sys.path:
    sys.path.insert(0, str(workspace_root))

from tools.hw_agent.core.interfaces import IHardwareProvider
from tools.hw_agent.providers.stm32_provider import Stm32Provider


def get_provider(target: str) -> IHardwareProvider:
    """Factory for hardware providers based on target name."""
    norm = target.upper().strip()
    if "STM32" in norm or "F446" in norm:
        return Stm32Provider()
    # Default fallback to STM32F446
    return Stm32Provider()


def cmd_pincat(args, provider: IHardwareProvider):
    pin_info = provider.get_pin_info(args.pin)
    data = pin_info.to_dict()
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

    print(f"\n==========================================")
    print(f" PIN: {data['pin_name']} (Target: {provider.target_name})")
    print(f"==========================================")
    print(f"Onboard Connection: {data['onboard_circuit']}")
    print(f"\n[Alternate Functions]:")
    for af, func in data['alternate_functions'].items():
        print(f"  - {af:<8}: {func}")
    if data['warnings']:
        print(f"\n[Hardware Warnings]:")
        for w in data['warnings']:
            print(f"  ! {w}")
    print()


def cmd_regcat(args, provider: IHardwareProvider):
    if args.register:
        reg_info = provider.get_register_info(args.peripheral, args.register)
        data = reg_info.to_dict()
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
            return

        print(f"\n==========================================")
        print(f" REGISTER: {args.peripheral.upper()}->{data['name']}")
        print(f" Address: {data['address_hex']} (Offset: {data['offset_hex']})")
        print(f" Reset: {data['reset_value_hex']}")
        print(f" Description: {data['description']}")
        print(f"==========================================")
        print(f"{'Bit':<6} {'Field':<15} {'Width':<8} {'Description'}")
        print(f"--------------------------------------------------")
        for bf in data['bitfields']:
            print(f"{bf['bit_offset']:<6} {bf['name']:<15} {bf['bit_width']:<8} {bf['description']}")
        print()
    else:
        p_info = provider.get_peripheral_info(args.peripheral)
        data = p_info.to_dict()
        if args.json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
            return

        print(f"\n==========================================")
        print(f" PERIPHERAL: {data['name']} (Bus: {data['bus_name']})")
        print(f" Base Address: {data['base_address_hex']}")
        print(f" Total Registers: {len(data['registers'])}")
        print(f"==========================================")
        for r_name, r in data['registers'].items():
            print(f"  {r['offset_hex']:<8} : {r_name:<16} (Reset: {r['reset_value_hex']})")
        print()


def cmd_clkcat(args, provider: IHardwareProvider):
    clk_info = provider.calculate_clock(args.peripheral, args.freq)
    data = clk_info.to_dict()
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

    print(f"\n==========================================")
    print(f" CLOCK CALCULATION: {data['peripheral']} (Target: {args.freq} Hz)")
    print(f" Source Bus: {data['source_bus']} ({data['bus_freq_hz'] / 1e6} MHz)")
    print(f"==========================================")
    print(f"Recommended Prescaler (PSC) : {data['prescaler']}")
    print(f"Recommended Auto-Reload (ARR): {data['period']}")
    print(f"Actual Resulting Frequency   : {data['actual_freq_hz']} Hz")
    print(f"Calculation Error Margin     : {data['error_percent']} %")
    print()


def cmd_dmacat(args, provider: IHardwareProvider):
    mappings = provider.get_dma_mapping(args.signal)
    data = [m.to_dict() for m in mappings]
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

    print(f"\n==========================================")
    print(f" DMA MAPPINGS FOR: {args.signal.upper()}")
    print(f"==========================================")
    if not data:
        print("  No DMA routing found for this signal.")
    else:
        for m in data:
            print(f"  Controller: {m['controller']} | Stream: {m['stream']} | Channel: {m['channel']}")
    print()


def cmd_hwlint(args, provider: IHardwareProvider):
    target_path = Path(args.source)
    if target_path.exists() and target_path.is_file():
        code = target_path.read_text(encoding="utf-8", errors="ignore")
    else:
        code = args.source

    violations = provider.lint_code(code)
    data = [v.to_dict() for v in violations]
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

    print(f"\n==========================================")
    print(f" HARDWARE LINT AUDIT ({len(violations)} issues found)")
    print(f"==========================================")
    if not violations:
        print(" [PASSED] Clean code! No silent hardware bugs detected.")
    else:
        for v in violations:
            print(f" [{v.severity}] {v.rule_id}: {v.message}")
            if v.suggested_fix:
                print(f"   -> Suggested Fix:\n      {v.suggested_fix}")
    print()


def main():
    common_parser = argparse.ArgumentParser(add_help=False)
    common_parser.add_argument("--target", default="STM32F446RE", help="Target microcontroller or board name")
    common_parser.add_argument("--json", action="store_true", help="Output in machine-readable JSON format for AI agents")

    parser = argparse.ArgumentParser(description="Unified Hardware Agent CLI Toolkit", parents=[common_parser])
    subparsers = parser.add_subparsers(dest="command", required=True)

    # pincat
    p_pin = subparsers.add_parser("pincat", parents=[common_parser], help="Inspect pin multiplexing, AF, and onboard circuits")
    p_pin.add_argument("pin", help="Pin name (e.g. PA5, PC13)")

    # regcat
    p_reg = subparsers.add_parser("regcat", parents=[common_parser], help="Inspect peripheral registers and bitfields from SVD")
    p_reg.add_argument("peripheral", help="Peripheral name (e.g. TIM2, USART1)")
    p_reg.add_argument("register", nargs="?", default=None, help="Specific register name (e.g. CR1)")

    # clkcat
    p_clk = subparsers.add_parser("clkcat", parents=[common_parser], help="Calculate timer prescaler and reload values")
    p_clk.add_argument("peripheral", help="Timer peripheral name (e.g. TIM2)")
    p_clk.add_argument("--freq", type=float, default=1.0, help="Target frequency in Hz (default: 1.0)")

    # dmacat
    p_dma = subparsers.add_parser("dmacat", parents=[common_parser], help="Resolve DMA streams and channels")
    p_dma.add_argument("signal", help="Peripheral signal name (e.g. USART1_RX, SPI1_TX)")

    # hwlint
    p_lint = subparsers.add_parser("hwlint", parents=[common_parser], help="Lint source code against hardware constraints")
    p_lint.add_argument("source", help="C source code string or path to .c file")

    args = parser.parse_args()
    provider = get_provider(args.target)

    if args.command == "pincat":
        cmd_pincat(args, provider)
    elif args.command == "regcat":
        cmd_regcat(args, provider)
    elif args.command == "clkcat":
        cmd_clkcat(args, provider)
    elif args.command == "dmacat":
        cmd_dmacat(args, provider)
    elif args.command == "hwlint":
        cmd_hwlint(args, provider)


if __name__ == "__main__":
    main()
