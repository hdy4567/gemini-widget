"""
Core interfaces and data models for Hardware Provider abstraction.
"""

from .models import (
    PinDescriptor,
    BitfieldDescriptor,
    RegisterDescriptor,
    PeripheralDescriptor,
    ClockCalculationResult,
    DmaMapping,
    LintViolation,
)
from .interfaces import IHardwareProvider, IModelProvider

__all__ = [
    "PinDescriptor",
    "BitfieldDescriptor",
    "RegisterDescriptor",
    "PeripheralDescriptor",
    "ClockCalculationResult",
    "DmaMapping",
    "LintViolation",
    "IHardwareProvider",
    "IModelProvider",
]
