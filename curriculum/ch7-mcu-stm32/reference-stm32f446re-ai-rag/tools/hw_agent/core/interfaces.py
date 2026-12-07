"""
Abstract base classes and contracts for Hardware Providers and Model Adapters.
"""

from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from .models import (
    PinDescriptor,
    RegisterDescriptor,
    PeripheralDescriptor,
    ClockCalculationResult,
    DmaMapping,
    LintViolation,
)


class IHardwareProvider(ABC):
    """
    Contract for hardware information providers.
    Implemented by MCU-specific providers (e.g. Stm32Provider, RaspberryPiProvider).
    """

    @property
    @abstractmethod
    def target_name(self) -> str:
        """Name of the target chip or board (e.g. 'STM32F446RE', 'RP2040')."""
        pass

    @abstractmethod
    def get_pin_info(self, pin_name: str) -> PinDescriptor:
        """
        Retrieves Alternate Function mappings, warnings, and onboard connection info for a pin.
        """
        pass

    @abstractmethod
    def get_peripheral_info(self, peripheral_name: str) -> PeripheralDescriptor:
        """
        Retrieves peripheral base address, bus name, and register catalog.
        """
        pass

    @abstractmethod
    def get_register_info(
        self, peripheral_name: str, register_name: str
    ) -> RegisterDescriptor:
        """
        Retrieves register offset, absolute address, reset value, and bitfield masks.
        """
        pass

    @abstractmethod
    def calculate_clock(
        self, peripheral_name: str, target_frequency_hz: float
    ) -> ClockCalculationResult:
        """
        Calculates optimal Prescaler (PSC) and Auto-Reload (ARR) register values.
        """
        pass

    @abstractmethod
    def get_dma_mapping(self, peripheral_signal: str) -> List[DmaMapping]:
        """
        Retrieves valid DMA Stream and Channel configurations for a peripheral signal.
        """
        pass

    @abstractmethod
    def lint_code(self, source_code: str) -> List[LintViolation]:
        """
        Scans C/C++ firmware code against hardware constraints (e.g. RCC gating, NVIC setup).
        """
        pass


class IModelProvider(ABC):
    """
    Contract for AI inference engines.
    Implemented by local backends (Ollama) or cloud backends (Claude, DeepSeek).
    """

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Name of the active model."""
        pass

    @abstractmethod
    def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Executes basic text generation."""
        pass

    @abstractmethod
    def query_with_hardware_context(
        self, prompt: str, hardware_context: Dict[str, Any]
    ) -> str:
        """Executes generation with deterministic hardware constraints injected."""
        pass
