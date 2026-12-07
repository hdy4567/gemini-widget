"""
Data transfer objects and domain models for hardware specification and linting.
"""

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any


@dataclass
class BitfieldDescriptor:
    """Represents a specific bitfield inside a hardware register."""
    name: str
    bit_offset: int
    bit_width: int
    description: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RegisterDescriptor:
    """Represents a hardware register with its memory mapping and bitfields."""
    name: str
    offset_hex: str
    address_hex: str
    reset_value_hex: str
    description: str
    bitfields: List[BitfieldDescriptor] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PeripheralDescriptor:
    """Represents a hardware peripheral block (e.g. TIM2, USART1)."""
    name: str
    base_address_hex: str
    bus_name: str
    description: str
    registers: Dict[str, RegisterDescriptor] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PinDescriptor:
    """Represents a physical MCU pin and its multiplexed functions."""
    pin_name: str
    alternate_functions: Dict[str, str] = field(default_factory=dict)
    onboard_circuit: Optional[str] = None
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ClockCalculationResult:
    """Represents calculated timer/bus prescaler values for a desired frequency."""
    peripheral: str
    source_bus: str
    bus_freq_hz: float
    prescaler: int
    period: int
    actual_freq_hz: float
    error_percent: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DmaMapping:
    """Represents DMA channel and stream routing for a peripheral signal."""
    peripheral: str
    signal: str
    controller: str
    stream: int
    channel: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LintViolation:
    """Represents a hardware constraint violation found in source code."""
    severity: str  # 'ERROR', 'WARNING', 'INFO'
    rule_id: str
    message: str
    line: Optional[int] = None
    suggested_fix: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
