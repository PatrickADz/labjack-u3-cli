"""Python interactive shell for LabJack U3 devices..
"""
from __future__ import annotations

from .device import LabJackU3
from .discovery import discover_devices
from .exceptions import (
    ChannelRangeError,
    ConfigError,
    DeviceConnectionError,
    DiscoveryError,
    DriverNotFoundError,
    LabJackU3Error,
    NotConnectedError,
    UnknownDeviceError,
)

__version__ = "0.1.0"

__all__ = [
    "LabJackU3",
    "discover_devices",
    "LabJackU3Error",
    "DriverNotFoundError",
    "DiscoveryError",
    "DeviceConnectionError",
    "NotConnectedError",
    "ChannelRangeError",
    "ConfigError",
    "UnknownDeviceError",
    "__version__",
]
