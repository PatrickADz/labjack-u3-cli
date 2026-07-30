"""Interactive shell for controlling one or more LabJack U3 devices.

Run with:

    python -m labjack_u3 shell

Every hardware command accepts an optional alias as its first argument,
so a command can always target a specific device explicitly ("dac hv 0
2.5"). If the alias is omitted, the command falls back to the currently
active device, set with 'connect' or 'use'. This avoids any ambiguity
about which physical unit a command is sent to when more than one
LabJack is connected at the same time.
"""
from __future__ import annotations

import argparse
import cmd
import shlex
from pathlib import Path
from typing import Callable, Dict, List, Optional

from . import config as config_module
from .device import LabJackU3
from .discovery import discover_devices
from .exceptions import LabJackU3Error, UnknownDeviceError


class LabJackShell(cmd.Cmd):
    intro = (
        "LabJack U3 interactive shell.\n"
        "Type 'help' or '?' for a list of commands, 'find' to scan for "
        "connected devices, or 'help <command>' for details on one command."
    )
    prompt = "labjack> "

    def __init__(self, config_path: Optional[Path] = None) -> None:
        super().__init__()
        self.config_path = (
            Path(config_path) if config_path else config_module.DEFAULT_CONFIG_PATH
        )
        self.known_devices: Dict[str, int] = config_module.load_devices(
            self.config_path
        )
        self.open_devices: Dict[str, LabJackU3] = {}
        self.active_alias: Optional[str] = None

    # -- internal helpers 

    def _resolve_target(self, alias: Optional[str]) -> LabJackU3:
        name = alias or self.active_alias
        if name is None:
            raise UnknownDeviceError(
                "No device specified and no active device selected. "
                "Use 'connect <alias>' first, or pass an alias explicitly."
            )
        device = self.open_devices.get(name)
        if device is None:
            raise UnknownDeviceError(
                f"'{name}' is not currently connected. Use 'connect {name}' first."
            )
        return device

    def _serial_for(self, token: str) -> int:
        if token in self.known_devices:
            return self.known_devices[token]
        try:
            return int(token)
        except ValueError as exc:
            raise UnknownDeviceError(
                f"'{token}' is not a known alias and not a valid serial "
                "number. Run 'find' to discover devices, then 'save' to "
                "store an alias for one."
            ) from exc

    @staticmethod
    def _print_error(exc: Exception) -> None:
        print(f"Error: {exc}")

    def _dispatch_hardware(
        self, arg: str, expected: int, action: Callable[[LabJackU3, List[str]], None]
    ) -> None:
        """Parse "[alias] <arg1> ... <argN>" and run action on the target device."""
        parts = shlex.split(arg)
        alias: Optional[str] = None
        if len(parts) == expected + 1:
            alias, *parts = parts
        if len(parts) != expected:
            print("Wrong number of arguments. Type 'help <command>' for usage.")
            return
        try:
            device = self._resolve_target(alias)
            action(device, parts)
        except LabJackU3Error as exc:
            self._print_error(exc)
        except ValueError:
            print("Arguments could not be parsed as numbers.")

    # -- discovery and configuration

    def do_find(self, arg: str) -> None:
        "Scan the USB bus for connected LabJack U3 devices. Usage: find"
        try:
            devices = discover_devices()
        except LabJackU3Error as exc:
            self._print_error(exc)
            return
        if not devices:
            print("No LabJack U3 devices were found.")
            return
        print(f"Found {len(devices)} device(s):")
        for entry in devices:
            local_id = entry.get("local_id")
            suffix = f"  local_id={local_id}" if local_id is not None else ""
            print(f"  serial={entry['serial']}{suffix}")

    do_devices = do_find

    def do_save(self, arg: str) -> None:
        "Save an alias/serial number pair to config.ini. Usage: save <alias> <serial>"
        parts = shlex.split(arg)
        if len(parts) != 2:
            print("Usage: save <alias> <serial>")
            return
        alias, serial_str = parts
        try:
            serial = int(serial_str)
        except ValueError:
            print("Serial number must be an integer.")
            return
        try:
            path = config_module.save_device(alias, serial, self.config_path)
        except LabJackU3Error as exc:
            self._print_error(exc)
            return
        self.known_devices[alias] = serial
        print(f"Saved '{alias}' = {serial} to {path}")

    # -- connection management

    def do_connect(self, arg: str) -> None:
        "Connect to a device. Usage: connect <alias|serial>"
        token = arg.strip()
        if not token:
            print("Usage: connect <alias|serial>")
            return
        try:
            serial = self._serial_for(token)
        except LabJackU3Error as exc:
            self._print_error(exc)
            return
        alias = token if token in self.known_devices else str(serial)
        device = LabJackU3(serial=serial, alias=alias)
        try:
            device.connect()
        except LabJackU3Error as exc:
            self._print_error(exc)
            return
        self.open_devices[device.alias] = device
        self.active_alias = device.alias
        print(f"Connected to '{device.alias}' (serial {device.serial}). Active device set.")

    def do_disconnect(self, arg: str) -> None:
        "Disconnect a device. Usage: disconnect [alias]"
        name = arg.strip() or self.active_alias
        if name is None or name not in self.open_devices:
            print("No matching connected device.")
            return
        self.open_devices[name].disconnect()
        del self.open_devices[name]
        if self.active_alias == name:
            self.active_alias = next(iter(self.open_devices), None)
        print(f"Disconnected '{name}'.")

    def do_use(self, arg: str) -> None:
        "Set the active device among already connected devices. Usage: use <alias>"
        name = arg.strip()
        if name not in self.open_devices:
            print(f"'{name}' is not connected. Connected devices: {list(self.open_devices)}")
            return
        self.active_alias = name
        print(f"Active device set to '{name}'.")

    def do_list(self, arg: str) -> None:
        "List connected devices and show which one is active. Usage: list"
        if not self.open_devices:
            print("No devices connected.")
            return
        for name, device in self.open_devices.items():
            marker = "*" if name == self.active_alias else " "
            print(f" {marker} {name}  serial={device.serial}")

    def do_status(self, arg: str) -> None:
        "Show the active device, connected devices, and known aliases. Usage: status"
        print(f"Active device: {self.active_alias}")
        print(f"Connected: {list(self.open_devices)}")
        print(f"Known aliases (from config): {self.known_devices}")

    # -- hardware commands

    def do_dac(self, arg: str) -> None:
        "Set a DAC output voltage. Usage: dac [alias] <channel 0|1> <voltage>"
        self._dispatch_hardware(arg, expected=2, action=self._do_dac_action)

    @staticmethod
    def _do_dac_action(device: LabJackU3, args: List[str]) -> None:
        channel, voltage = int(args[0]), float(args[1])
        device.set_dac(channel, voltage)
        print(f"DAC{channel} on '{device.alias}' set to {voltage} V")

    def do_readdac(self, arg: str) -> None:
        "Read back a DAC output voltage. Usage: readdac [alias] <channel 0|1>"
        self._dispatch_hardware(arg, expected=1, action=self._do_readdac_action)

    @staticmethod
    def _do_readdac_action(device: LabJackU3, args: List[str]) -> None:
        channel = int(args[0])
        value = device.get_dac(channel)
        print(f"DAC{channel} on '{device.alias}' reads {value} V")

    def do_fio(self, arg: str) -> None:
        "Set a digital output line. Usage: fio [alias] <channel 0-7> <0|1>"
        self._dispatch_hardware(arg, expected=2, action=self._do_fio_action)

    @staticmethod
    def _do_fio_action(device: LabJackU3, args: List[str]) -> None:
        channel, state = int(args[0]), int(args[1])
        device.set_fio(channel, state)
        print(f"FIO{channel} on '{device.alias}' set to {state}")

    def do_readfio(self, arg: str) -> None:
        "Read a digital I/O line state. Usage: readfio [alias] <channel 0-7>"
        self._dispatch_hardware(arg, expected=1, action=self._do_readfio_action)

    @staticmethod
    def _do_readfio_action(device: LabJackU3, args: List[str]) -> None:
        channel = int(args[0])
        state = device.get_fio(channel)
        print(f"FIO{channel} on '{device.alias}' reads {state}")

    def do_adc(self, arg: str) -> None:
        "Read an analog input voltage. Usage: adc [alias] <channel 0-3>"
        self._dispatch_hardware(arg, expected=1, action=self._do_adc_action)

    @staticmethod
    def _do_adc_action(device: LabJackU3, args: List[str]) -> None:
        channel = int(args[0])
        voltage = device.read_ain(channel)
        print(f"AIN{channel} on '{device.alias}' reads {voltage:.4f} V")

    # -- exit

    def do_exit(self, arg: str) -> bool:
        "Disconnect all devices and exit the shell. Usage: exit"
        for device in list(self.open_devices.values()):
            device.disconnect()
        print("Goodbye.")
        return True

    do_quit = do_exit

    def do_EOF(self, arg: str) -> bool:
        print()
        return self.do_exit(arg)

    def emptyline(self) -> None:
        # Do not repeat the last command on an empty line, unlike the
        # default cmd.Cmd behavior.
        pass


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        prog="labjack_u3", description="LabJack U3 interactive shell."
    )
    parser.add_argument("command", choices=["shell"], help="Command to run.")
    parser.add_argument(
        "--config", type=Path, default=None, help="Path to config.ini (default: ./config.ini)"
    )
    args = parser.parse_args(argv)
    if args.command == "shell":
        LabJackShell(config_path=args.config).cmdloop()


if __name__ == "__main__":
    main()
