"""Thin wrapper around LabJackPython's u3.U3 class.

Each LabJackU3 instance is bound to a single physical device by serial
number, never by local ID or by "first device found". This matters
whenever more than one U3 is connected at the same time (for example an
HV and an LV unit on the same bench): selecting by serial number is the
only way to guarantee that a command reaches the intended device.
"""
from __future__ import annotations

from typing import Optional

from .exceptions import (
    ChannelRangeError,
    DeviceConnectionError,
    DriverNotFoundError,
    NotConnectedError,
)

# Modbus register addresses for the two analog outputs, as documented in the
# U3 Modbus map (readRegister/writeRegister give a simpler alternative to the
# DAC16 feedback command for this driver's purposes).
DAC_REGISTERS = {0: 5000, 1: 5002}

# FIO0-FIO7 are the only digital lines exposed by this driver. EIO/CIO are
# left untouched since this suite's hardware only wires up the FIO bank.
FIO_CHANNEL_RANGE = range(0, 8)

# AIN0-AIN3 covers the analog inputs used on this bench setup.
AIN_CHANNEL_RANGE = range(0, 4)


class LabJackU3:
    """Represents one physical LabJack U3, identified by serial number."""

    def __init__(self, serial: int, alias: Optional[str] = None) -> None:
        self.serial = int(serial)
        self.alias = alias or str(self.serial)
        self._device = None  # underlying u3.U3 instance once connected

    @property
    def is_connected(self) -> bool:
        return self._device is not None

    def connect(self) -> "LabJackU3":
        """Open the USB connection to this device, if not already open."""
        if self.is_connected:
            return self

        try:
            import u3
        except ImportError as exc:
            raise DriverNotFoundError(
                "LabJackPython is not installed. Run "
                "'pip install LabJackPython' and make sure the UD driver "
                "(Windows) or the Exodriver (Linux/macOS) is installed."
            ) from exc

        device = u3.U3(autoOpen=False)
        try:
            device.open(firstFound=False, serial=self.serial)
        except Exception as exc:  # noqa: BLE001 - surface any backend failure
            raise DeviceConnectionError(
                f"Could not open LabJack U3 with serial number {self.serial} "
                f"(alias '{self.alias}'). Check the USB connection, that no "
                "other program has it open, and that the driver is installed."
            ) from exc

        # All digital lines start as digital, not analog, on this device.
        device.configIO(FIOAnalog=0)
        self._device = device
        return self

    def disconnect(self) -> None:
        """Close the USB connection, if open. Safe to call more than once."""
        if self._device is not None:
            try:
                self._device.close()
            finally:
                self._device = None

    def __enter__(self) -> "LabJackU3":
        return self.connect()

    def __exit__(self, exc_type, exc_value, traceback) -> bool:
        self.disconnect()
        return False

    def _require_connection(self) -> None:
        if not self.is_connected:
            raise NotConnectedError(
                f"Device '{self.alias}' (serial {self.serial}) is not connected."
            )

    # -- digital I/O 
    def set_fio(self, channel: int, state: int) -> None:
        """Drive an FIO line high (1) or low (0)."""
        self._require_connection()
        if channel not in FIO_CHANNEL_RANGE:
            raise ChannelRangeError(f"FIO channel must be 0-7, got {channel}.")
        if state not in (0, 1):
            raise ChannelRangeError("FIO state must be 0 or 1.")
        self._device.setDOState(channel, state=state)

    def get_fio(self, channel: int) -> int:
        """Read the current state of an FIO line without changing direction."""
        self._require_connection()
        if channel not in FIO_CHANNEL_RANGE:
            raise ChannelRangeError(f"FIO channel must be 0-7, got {channel}.")
        return self._device.getDIOState(channel)

    # -- analog input 

    def read_ain(self, channel: int) -> float:
        """Read the voltage on an analog input channel."""
        self._require_connection()
        if channel not in AIN_CHANNEL_RANGE:
            raise ChannelRangeError(f"AIN channel must be 0-3, got {channel}.")
        return self._device.getAIN(channel)

    # -- analog output (DAC)

    def set_dac(self, channel: int, voltage: float) -> None:
        """Set the output voltage of DAC0 or DAC1."""
        self._require_connection()
        if channel not in DAC_REGISTERS:
            raise ChannelRangeError("DAC channel must be 0 or 1.")
        self._device.writeRegister(DAC_REGISTERS[channel], float(voltage))

    def get_dac(self, channel: int) -> float:
        """Read back the voltage currently set on DAC0 or DAC1."""
        self._require_connection()
        if channel not in DAC_REGISTERS:
            raise ChannelRangeError("DAC channel must be 0 or 1.")
        return self._device.readRegister(DAC_REGISTERS[channel])

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        status = "connected" if self.is_connected else "disconnected"
        return f"LabJackU3(alias={self.alias!r}, serial={self.serial}, {status})"
