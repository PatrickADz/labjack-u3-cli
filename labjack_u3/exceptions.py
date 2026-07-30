"""Typed exception hierarchy for the labjack_u3 package.

Every error raised by this package inherits from LabJackU3Error, so callers
can catch a single base class when they do not need to distinguish the
specific failure, or catch the specific subclass when they do.
"""
from __future__ import annotations


class LabJackU3Error(Exception):
    """Base class for all exceptions raised by this package."""


class DriverNotFoundError(LabJackU3Error):
    """Raised when LabJackPython, the UD driver, or the Exodriver is missing.

    This is distinct from a connection failure: it means the Python
    environment cannot even talk to the LabJack subsystem, usually because
    LabJackPython is not installed or the underlying driver could not be
    loaded by the operating system.
    """


class DiscoveryError(LabJackU3Error):
    """Raised when scanning the USB bus for connected devices fails."""


class DeviceConnectionError(LabJackU3Error):
    """Raised when a specific device could not be opened."""


class NotConnectedError(LabJackU3Error):
    """Raised when an operation is attempted on a device that is not open."""


class ChannelRangeError(LabJackU3Error):
    """Raised when a requested channel, register, or value is out of range."""


class ConfigError(LabJackU3Error):
    """Raised when the configuration file is missing, unreadable, or malformed."""


class UnknownDeviceError(LabJackU3Error):
    """Raised when an alias or serial number does not match a known device."""
