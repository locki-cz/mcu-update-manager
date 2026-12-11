from __future__ import annotations

from pathlib import Path
from typing import Any
import json
from contextlib import contextmanager
import os
import threading

from .io_utils import atomic_write_json

_mapping_lock = threading.RLock()


@contextmanager
def mapping_lock(path: str | Path):
    with _mapping_lock:
        lock_path = Path(str(Path(path).expanduser()) + ".lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a+b") as lock:
            if os.name == "posix":
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == "posix":
                    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def validate_devices(data: Any) -> dict[str, Any]:
    if data is None:
        return {"devices": []}
    if not isinstance(data, dict) or not isinstance(data.get("devices"), list):
        raise ValueError("Device mapping must contain a devices list.")
    ids = set()
    for row in data["devices"]:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
            raise ValueError("Every device mapping needs a string ID.")
        if row["id"] in ids:
            raise ValueError("Duplicate device ID in mapping.")
        ids.add(row["id"])
        if "confirmed_by_user" in row and not isinstance(row["confirmed_by_user"], bool):
            raise ValueError("confirmed_by_user must be a boolean.")
        for key in ("serial", "canbus_uuid", "can_interface", "confirmed_profile", "transport", "cartographer_revision"):
            if key in row and not isinstance(row[key], str):
                raise ValueError(f"Device {key} must be a string.")
    return data


def load_devices(path: str | Path | None) -> dict[str, Any]:
    if not path:
        return {"devices": []}

    file = Path(path).expanduser()
    if not file.exists():
        return {"devices": []}

    try:
        import yaml  # type: ignore

        return validate_devices(yaml.safe_load(file.read_text(encoding="utf-8")))
    except ModuleNotFoundError:
        text = file.read_text(encoding="utf-8")
        if not text.strip():
            return {"devices": []}
        try:
            return validate_devices(json.loads(text))
        except json.JSONDecodeError as exc:
            raise ValueError("PyYAML is required to read legacy YAML device mappings.") from exc


def devices_by_id(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(device.get("id")): dict(device) for device in data.get("devices", []) if device.get("id")}


def apply_confirmed_device(device: dict[str, Any], confirmed: dict[str, Any] | None) -> None:
    if device.get("transport") == "dfu":
        confirmed = None
    if confirmed:
        try:
            require_live_identity(device, confirmed)
        except ValueError:
            confirmed = None
    if not confirmed:
        device.pop("confirmed_device", None)
        device["confirmation_status"] = "needs_confirmation"
        device["confirmed_profile"] = None
        device["confirmed_by_user"] = False
        return

    profile = confirmed.get("confirmed_profile")
    device["confirmed_profile"] = profile
    device["confirmed_by_user"] = confirmed.get("confirmed_by_user") is True
    device["confirmation_status"] = "confirmed" if profile and device["confirmed_by_user"] else "needs_confirmation"
    device["confirmed_device"] = confirmed


def confirm_device(
    devices_path: str | Path,
    discovery_path: str | Path,
    device_id: str,
    profile_id: str,
    cartographer_revision: str | None = None,
) -> dict[str, Any]:
    with mapping_lock(devices_path):
        return _confirm_device(devices_path, discovery_path, device_id, profile_id, cartographer_revision)


def _confirm_device(devices_path, discovery_path, device_id, profile_id, cartographer_revision=None):
    discovery = json.loads(Path(discovery_path).read_text(encoding="utf-8"))
    discovered_devices = {device["id"]: device for device in discovery.get("devices", [])}
    if device_id not in discovered_devices:
        raise ValueError(f"Device not found in discovery: {device_id}")

    discovered = discovered_devices[device_id]
    if discovered.get("transport") == "dfu":
        raise ValueError("DFU/BOOTSEL identity is transient. Use the wizard's per-write confirmation; it cannot be saved for later.")
    from .cartographer import is_cartographer_device
    if "cartographer" in profile_id.lower() or is_cartographer_device(discovered) or cartographer_revision is not None:
        from .cartographer_hardware import validate_revision
        validate_revision(cartographer_revision, discovered)
    data = load_devices(devices_path)
    existing = devices_by_id(data)
    existing[device_id] = clean_empty_values(
        {
            "id": device_id,
            "mcu_section": discovered.get("mcu_section"),
            "transport": discovered.get("transport"),
            "can_interface": discovered.get("can_interface"),
            "canbus_uuid": discovered.get("canbus_uuid"),
            "serial": discovered.get("serial"),
            "detected_chip": discovered.get("detected_chip"),
            "confirmed_profile": profile_id,
            "confirmed_by_user": True,
            "cartographer_revision": cartographer_revision,
        }
    )

    output = {"devices": [clean_empty_values(existing[key]) for key in sorted(existing)]}
    # JSON is a YAML subset and preserves all scalar types and special characters.
    atomic_write_json(Path(devices_path).expanduser(), validate_devices(output))
    return output


def require_live_identity(device: dict[str, Any], confirmed: dict[str, Any]) -> None:
    if confirmed.get("confirmed_by_user") is not True or not confirmed.get("confirmed_profile"):
        raise ValueError("An explicit hardware profile confirmation is required.")
    transport = device.get("transport")
    if transport not in {"usb", "can"} or confirmed.get("transport") != transport:
        raise ValueError("Live transport does not match the confirmed device.")
    keys = ("canbus_uuid", "can_interface") if transport == "can" else ("serial",)
    for key in keys:
        value = device.get(key)
        if not isinstance(value, str) or not value or value != confirmed.get(key):
            raise ValueError(f"Live {key} does not match the confirmed device. Rescan and review before writing.")
    chip = confirmed.get("detected_chip")
    if chip and device.get("detected_chip") and chip != device["detected_chip"]:
        raise ValueError("Live MCU processor differs from the confirmed processor.")


def clean_empty_values(data: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in data.items() if value not in (None, "", [])}


def dump_devices_yaml(data: dict[str, Any]) -> str:
    return json.dumps(validate_devices(data), indent=2) + "\n"


def parse_devices_yaml(text: str) -> dict[str, Any]:
    devices: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue

        line = raw_line.strip()
        if line == "devices:":
            continue

        if line.startswith("- "):
            if current:
                devices.append(current)
            current = {}
            key, value = split_key_value(line[2:])
            current[key] = parse_scalar(value)
            continue

        if current is not None and ":" in line:
            key, value = split_key_value(line)
            current[key] = parse_scalar(value)

    if current:
        devices.append(current)

    return {"devices": devices}


def split_key_value(text: str) -> tuple[str, str]:
    key, _, value = text.partition(":")
    return key.strip(), value.strip()


def parse_scalar(value: str) -> Any:
    if value == "true":
        return True
    if value == "false":
        return False
    return value
