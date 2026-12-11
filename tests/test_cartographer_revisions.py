import json

import pytest

from mcu_update_manager.cartographer import cartographer_hardware_info, cartographer_probe_version, inspect_cartographer_device
from mcu_update_manager.cartographer_hardware import REVISIONS, validate_revision, validate_revision_firmware
from mcu_update_manager.devices import apply_confirmed_device, confirm_device, load_devices


@pytest.mark.parametrize("revision,family,chip", [
    ("v2", "v3", "stm32f042x6"), ("v3", "v3", "stm32f042x6"),
    ("v4.0", "v4", "stm32g431xx"), ("v4.1", "v4", "stm32g431xx"), ("v4.2", "v4", "stm32g431xx"),
])
def test_revision_is_explicit_and_saved_to_live_identity(tmp_path, revision, family, chip):
    device = {"id": "cartographer", "transport": "can", "canbus_uuid": "123456abcdef",
              "can_interface": "can0", "detected_chip": chip}
    discovery = tmp_path / "discovery.json"
    mapping = tmp_path / "devices.yaml"
    discovery.write_text(json.dumps({"devices": [device]}))
    with pytest.raises(ValueError, match="exact Cartographer"):
        confirm_device(mapping, discovery, device["id"], "cartographer_can")
    assert not mapping.exists()
    confirm_device(mapping, discovery, device["id"], "cartographer_can", revision)
    saved = load_devices(mapping)["devices"][0]
    assert saved["cartographer_revision"] == revision
    apply_confirmed_device(device, saved)
    assert cartographer_probe_version(device) == family
    assert cartographer_hardware_info(device)["confirmed_revision"] == revision
    replacement = {**device, "canbus_uuid": "abcdef123456"}
    replacement.pop("confirmed_device", None)
    apply_confirmed_device(replacement, saved)
    assert not replacement["confirmed_by_user"]


def test_revision_must_match_known_processor_and_generation():
    for revision in (None, "v1", "v4", "v5", "V4.2"):
        with pytest.raises(ValueError):
            validate_revision(revision, {})
    with pytest.raises(ValueError, match="MCU"):
        validate_revision("v3", {"detected_chip": "stm32g431xx"})
    with pytest.raises(ValueError, match="generation"):
        validate_revision("v4.1", {"firmware_version": "CARTOGRAPHER v3 6.2.0"})


def test_v42_minimum_and_v2_protocol_limit_are_not_bypassed():
    for version in ("6.2.0", "5.0.0", "unknown"):
        with pytest.raises(ValueError, match="6.3.0"):
            validate_revision_firmware("v4.2", {}, version)
    validate_revision_firmware("v4.2", {}, "6.3.0")
    validate_revision_firmware("v4.1", {}, "6.2.0")
    with pytest.raises(ValueError, match="original"):
        validate_revision_firmware("v2", {"transport": "can"}, "6.2.0", "USB")


def test_dfu_requires_physical_revision_and_matching_family_before_any_write():
    from unittest.mock import patch
    from mcu_update_manager.cartographer import flash_cartographer_dfu
    args = dict(cartographer_firmware_path=None, firmware_version="6.2.0", target_protocol="USB", execute=True)
    with patch("mcu_update_manager.cartographer.subprocess.run") as run:
        with pytest.raises(ValueError, match="physical"):
            flash_cartographer_dfu(**args, probe_version="v4")
        with pytest.raises(ValueError, match="6.3.0"):
            flash_cartographer_dfu(**args, probe_version="v4", hardware_revision="v4.2")
        with pytest.raises(ValueError, match="family"):
            flash_cartographer_dfu(**args, probe_version="v3", hardware_revision="v4.1")
        run.assert_not_called()


def test_usb_to_can_deployer_requires_a_v4_revision_before_any_write():
    from unittest.mock import patch
    from mcu_update_manager.cartographer import switch_cartographer_usb_to_can
    args = dict(cartographer_firmware_path=None, device_serial="/dev/example", execute=True)
    with patch("mcu_update_manager.cartographer.subprocess.run") as run:
        with pytest.raises(ValueError, match="exact Cartographer"):
            switch_cartographer_usb_to_can(**args)
        with pytest.raises(ValueError, match="only"):
            switch_cartographer_usb_to_can(**args, hardware_revision="v3")
        run.assert_not_called()


def test_catalog_filters_v42_without_inventing_a_new_firmware_family(tmp_path):
    (tmp_path / "firmware_list.csv").write_text(
        "filepath,filename,firmware_type,protocol,process,probe_version,firmware_version,can_speed,is_lite,min_plugin_version\n"
        "old.bin,old.bin,Cartographer,CAN,Update,v4,6.2.0,1000000,No,1.6.0\n"
        "new.bin,new.bin,Cartographer,CAN,Update,v4,6.3.0,1000000,No,1.6.0\n")
    device = {"id": "cartographer", "transport": "can", "firmware_version": "CARTOGRAPHER v4 6.2.0",
              "confirmed_device": {"cartographer_revision": "v4.2"}}
    vendor = inspect_cartographer_device(device, cartographer_firmware_path=str(tmp_path))
    assert vendor["probe_version"] == "v4"
    assert [row["version"] for row in vendor["available_versions"]] == ["6.3.0"]
    assert set(REVISIONS) == {"v2", "v3", "v4.0", "v4.1", "v4.2"}
