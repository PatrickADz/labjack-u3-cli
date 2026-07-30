"""Configuration handling for labjack_u3.

Device aliases are stored in an INI file under a single [devices] section,
mapping a human-readable alias (for example "hv" or "lv") to the integer
serial number of a physical LabJack U3. The file read by default is
config.ini in the current working directory; it is expected to be copied
from config.example.ini and is listed in .gitignore so that real serial
numbers never end up committed to the repository.
"""
from __future__ import annotations

import configparser
from pathlib import Path
from typing import Dict, Optional, Union

from .exceptions import ConfigError

DEFAULT_CONFIG_PATH = Path("config.ini")
DEVICES_SECTION = "devices"

PathLike = Union[str, Path]


def load_devices(config_path: Optional[PathLike] = None) -> Dict[str, int]:
    """Return the alias serial number mapping stored in the config file.

    If the file does not exist, an empty mapping is returned rather than an
    error, since a fresh checkout of the repository will not have a
    config.ini until the user creates one.
    """
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.exists():
        return {}

    parser = configparser.ConfigParser()
    try:
        parser.read(path, encoding="utf-8")
    except configparser.Error as exc:
        raise ConfigError(f"Could not parse {path}: {exc}") from exc

    if DEVICES_SECTION not in parser:
        return {}

    devices: Dict[str, int] = {}
    for alias, serial in parser[DEVICES_SECTION].items():
        try:
            devices[alias] = int(serial)
        except ValueError as exc:
            raise ConfigError(
                f"Invalid serial number for alias '{alias}' in {path}: {serial!r}"
            ) from exc
    return devices


def save_device(
    alias: str, serial: int, config_path: Optional[PathLike] = None
) -> Path:
    """Add or update a single alias/serial pair in the config file.

    Existing entries and any other sections in the file are preserved.
    Returns the path that was written, so the caller can report it back to
    the user.
    """
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH

    parser = configparser.ConfigParser()
    if path.exists():
        try:
            parser.read(path, encoding="utf-8")
        except configparser.Error as exc:
            raise ConfigError(f"Could not parse {path}: {exc}") from exc

    if DEVICES_SECTION not in parser:
        parser[DEVICES_SECTION] = {}

    parser[DEVICES_SECTION][alias] = str(int(serial))

    with path.open("w", encoding="utf-8") as handle:
        parser.write(handle)

    return path
