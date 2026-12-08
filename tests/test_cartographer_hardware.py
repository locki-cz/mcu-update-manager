from mcu_update_manager.cartographer import cartographer_hardware_info
from mcu_update_manager.cfg_parser import KlipperConfigParser
import json


def inspect(tmp_path, text, firmware="CARTOGRAPHER v4 6.3.0"):
    root = tmp_path / "printer.cfg"
    root.write_text(text)
    device = {"id": "probe", "name": "probe", "mcu_section": "mcu probe", "firmware_version": firmware}
    return cartographer_hardware_info(device, KlipperConfigParser(root).parse().sections)


def test_sensor_is_bound_to_the_probe_not_the_toolhead(tmp_path):
    hardware = inspect(tmp_path, """
[adxl345 toolhead]
cs_pin: ebb:PA0
[lis2dw probe]
i2c_mcu: probe
i2c_bus: i2c1_PA13_PA14
""")
    assert hardware["generation"] == "v4"
    assert hardware["revision"] is None
    assert hardware["configured_accelerometer"] == "LIS2DW"
    assert hardware["accelerometer_sources"][0]["section"] == "lis2dw probe"


def test_old_spi_lis2_and_adxl_are_supported_with_includes(tmp_path):
    extra = tmp_path / "probe.cfg"
    extra.write_text("[adxl345 probe]\ncs_pin: ^probe:PA0\n")
    hardware = inspect(tmp_path, "[include probe.cfg]\n# [lis2dw]\n# cs_pin: probe:PA0\n")
    assert hardware["configured_accelerometer"] == "ADXL345"
    assert hardware["accelerometer_sources"][0]["file"] == str(extra.resolve())
    hardware = inspect(tmp_path, "[lis2dw]\ncs_pin: probe:PA3\n", "CARTOGRAPHER v3 6.2.0")
    assert hardware["generation"] == "v3"
    assert hardware["configured_accelerometer"] == "LIS2DW"


def test_firmware_version_and_build_capabilities_do_not_prove_a_sensor_or_subrevision(tmp_path):
    hardware = inspect(tmp_path, "[adxl345]\ncs_pin: ebb:PA0\n")
    assert hardware["revision"] is None
    assert hardware["accelerometer_status"] == "unknown"
    assert hardware["configured_accelerometer"] is None
    hardware = inspect(tmp_path, "", "CARTOGRAPHER v4.2 6.3.0")
    assert hardware["revision"] == "V4.2"
    assert hardware["configured_accelerometer"] is None


def test_conflicting_config_is_not_guessed(tmp_path):
    hardware = inspect(tmp_path, "[adxl345]\ncs_pin: probe:PA0\n[lis2dw]\ni2c_mcu: probe\n")
    assert hardware["accelerometer_status"] == "conflicting"
    assert hardware["configured_accelerometer"] is None


def test_discovery_exposes_configured_sensor_without_hardware_probing(tmp_path):
    from mcu_update_manager.discovery import DiscoverOptions, discover
    config = tmp_path / "printer.cfg"
    config.write_text("[mcu probe]\ncanbus_uuid: abcdef123456\n[lis2dw probe]\ni2c_mcu: probe\n")
    runtime = tmp_path / "objects.json"
    runtime.write_text(json.dumps({"mcu probe": {"mcu_version": "CARTOGRAPHER v4 6.3.0",
                                                "mcu_constants": {"MCU": "stm32g431xx"}}}))
    result = discover(DiscoverOptions(printer_cfg=str(config), moonraker_url=None,
        printer_objects_json=str(runtime), configured_only=True, devices_path=str(tmp_path / "devices.yaml"),
        katapult_path=str(tmp_path / "no-katapult"), klipper_path=None, kalico_path=None,
        cartographer_firmware_path=str(tmp_path / "no-firmware")), profiles=[])
    hardware = result["devices"][0]["vendor_firmware"]["hardware"]
    assert hardware["configured_accelerometer"] == "LIS2DW"
    assert hardware["revision"] is None


def test_upstream_stale_filename_does_not_change_selected_image_path():
    from mcu_update_manager.cartographer import CartographerFirmware, version_options
    path = "v4/firmware/6.3.0/CartographerV4_6.3.0_CAN_1M_full_8kib_offset.bin"
    entry = CartographerFirmware.from_row({"filepath": path, "filename": "CartographerV4_6.2.0_CAN_1M_full_8kib_offset.bin",
        "firmware_type": "Cartographer", "protocol": "CAN", "process": "Update", "probe_version": "v4",
        "firmware_version": "6.3.0", "can_speed": "1000000", "is_lite": "No"})
    option = version_options([entry])[0]
    assert option["version"] == "6.3.0"
    assert option["firmware"]["full"]["path"] == path
