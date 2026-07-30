"""Discovery of connected LabJack U3 devices.

This module delegates to LabJackPython's own
bus scan (LabJackPython.listAll) and normalizes the result into a plain
list of dictionaries, so the rest of the package never has to deal with
LabJackPython's internal data structures directly.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .exceptions import DiscoveryError, DriverNotFoundError

U3_PRODUCT_ID = 3


def discover_devices() -> List[Dict[str, Any]]:
    """Scan the USB bus and return the connected LabJack U3 devices.

    Each entry in the returned list is a dictionary with at least a
    "serial" key (int). A "local_id" key is included when LabJackPython
    reports one.

    Raises DriverNotFoundError if LabJackPython or the underlying UD
    driver / Exodriver could not be imported, and DiscoveryError if the
    bus scan itself fails for any other reason.
    """
    try:
        import LabJackPython
    except ImportError as exc:
        raise DriverNotFoundError(
            "LabJackPython is not installed, or the UD driver / Exodriver "
            "could not be loaded. See the README installation section for "
            "your operating system."
        ) from exc

    try:
        raw_devices = LabJackPython.listAll(U3_PRODUCT_ID)
    except Exception as exc:  # noqa: BLE001 - surface any backend failure
        raise DiscoveryError(
            f"Could not scan the USB bus for LabJack U3 devices: {exc}"
        ) from exc

    entries = raw_devices.values() if isinstance(raw_devices, dict) else raw_devices

    devices: List[Dict[str, Any]] = []
    for entry in entries:
        serial = entry.get("serial") if hasattr(entry, "get") else None
        if serial is None and hasattr(entry, "get"):
            serial = entry.get("serialNumber")
        if serial is None:
            continue
        device: Dict[str, Any] = {"serial": int(serial)}
        if hasattr(entry, "get") and entry.get("localId") is not None:
            device["local_id"] = entry.get("localId")
        devices.append(device)

    return devices
