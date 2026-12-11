"""Physical probe revisions are not firmware catalog generations."""
from __future__ import annotations

import re

REVISIONS = {
    "v2": {"label": "V2", "family": "v3", "chip": "stm32f042", "sensor": None},
    "v3": {"label": "V3", "family": "v3", "chip": "stm32f042", "sensor": "ADXL345"},
    "v4.0": {"label": "V4 / V4.0", "family": "v4", "chip": "stm32g431", "sensor": "ADXL345"},
    "v4.1": {"label": "V4.1", "family": "v4", "chip": "stm32g431", "sensor": "ADXL345"},
    "v4.2": {"label": "V4.2", "family": "v4", "chip": "stm32g431", "sensor": "LIS2DW"},
}
HARDWARE_DOC = "https://docs.cartographer3d.com/cartographer-probe/which-version/"


def confirmed_revision(device):
    return (device.get("confirmed_device") or {}).get("cartographer_revision") or device.get("cartographer_revision")


def validate_revision(revision, device):
    if revision not in REVISIONS:
        raise ValueError("Select the exact Cartographer hardware revision: V2, V3, V4.0, V4.1 or V4.2.")
    spec = REVISIONS[revision]
    chip = str(device.get("detected_chip") or "").lower()
    if chip and not chip.startswith(spec["chip"]):
        raise ValueError(f"Cartographer {spec['label']} does not match the detected MCU {chip}.")
    firmware = str(device.get("firmware_version") or "").lower()
    generation = re.search(r"cartographer\s+v([234])\b", firmware)
    if generation and ("v3" if generation[1] in {"2", "3"} else "v4") != spec["family"]:
        raise ValueError("Selected Cartographer revision does not match the running firmware generation.")
    return spec


def validate_revision_firmware(revision, device, version, target_protocol=None):
    spec = validate_revision(revision, device)
    if revision == "v4.2":
        match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(version))
        if not match or tuple(map(int, match.groups())) < (6, 3, 0):
            raise ValueError("Cartographer V4.2 (LIS2DW) requires firmware 6.3.0 or later.")
    current_protocol = "CAN" if device.get("transport") == "can" else "USB"
    if revision == "v2" and target_protocol and target_protocol.upper() != current_protocol:
        raise ValueError("Cartographer V2 must retain its original USB / CAN hardware protocol.")
    return spec
