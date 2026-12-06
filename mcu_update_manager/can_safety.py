"""Read-only, fail-closed CAN link configuration checks."""
import json
import re
import subprocess


def interface_bitrate(interface):
    if not isinstance(interface, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}", interface):
        raise ValueError("Invalid CAN interface.")
    result = subprocess.run(["ip", "-json", "-details", "link", "show", "dev", interface],
                            check=True, capture_output=True, text=True, timeout=5)
    links = json.loads(result.stdout)
    if not isinstance(links, list) or len(links) != 1:
        raise ValueError("Cannot identify the selected CAN interface.")
    link = links[0]
    info = link.get("linkinfo", {})
    bitrate = info.get("info_data", {}).get("bittiming", {}).get("bitrate")
    if (link.get("ifname") != interface or info.get("info_kind") != "can"
            or "UP" not in link.get("flags", []) or type(bitrate) is not int or bitrate <= 0):
        raise ValueError("Selected CAN interface is down or has no verifiable bitrate.")
    return str(bitrate)


def require_device_bitrate(device, expected):
    if device.get("transport") != "can":
        return
    actual = interface_bitrate(device.get("can_interface"))
    if not expected or actual != str(expected):
        raise ValueError(f"Firmware CAN bitrate {expected!r} does not match the live interface bitrate {actual}.")
def bridge_usb_port(interface: str):
    from pathlib import Path
    import re
    if not isinstance(interface, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", interface):
        raise ValueError("Invalid CAN interface.")
    device = (Path('/sys/class/net') / interface / 'device').resolve(strict=True)
    for parent in (device, *device.parents):
        if (parent / 'idVendor').is_file() and (parent / 'idProduct').is_file():
            return parent
    raise ValueError('The selected CAN bridge has no identifiable physical USB port.')
