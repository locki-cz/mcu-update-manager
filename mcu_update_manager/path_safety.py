"""Validate externally selected names before filesystem access."""

from __future__ import annotations

from pathlib import Path
import re


def device_component(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value):
        raise ValueError("Invalid device ID: use a single alphanumeric path component.")
    return value


def contained_path(root: str | Path, path: str | Path) -> Path:
    configured_root = Path(root).expanduser().absolute()
    base = configured_root.resolve()
    original = Path(path).expanduser().absolute()
    resolved = original.resolve()
    if resolved == base or base not in resolved.parents:
        raise ValueError("Path escapes its permitted directory.")
    for candidate in (original, *original.parents):
        if candidate == configured_root:
            break
        if candidate.is_symlink():
            raise ValueError("Symlinks beneath the permitted directory are not accepted.")
    return resolved


def device_directory(root: str | Path, device_id: str) -> Path:
    return contained_path(root, Path(root).expanduser() / device_component(device_id))


def vendor_firmware_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute() or "\\" in relative:
        raise ValueError("Invalid vendor firmware path.")
    return contained_path(root / "firmware", root / "firmware" / relative)
