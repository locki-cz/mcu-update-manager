import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from mcu_update_manager.dfu_flash import benign_stm32_leave_error as benign_dfu_leave_error, direct_dfu_leave_error, firmware_targets, profile_catalog, profile_settings, target_build_config
from mcu_update_manager.flash_firmware import benign_stm32_leave_error as benign_update_leave_error, validate_preflight, verify_usb_runtime
from mcu_update_manager.flash_plan import direct_usb_flash_steps
from mcu_update_manager.profiles import HardwareProfile


class DfuFlashTest(unittest.TestCase):
    def test_existing_manta_katapult_continuation_never_uses_dfu(self):
        from mcu_update_manager.dfu_flash import dfu_flash, verify_katapult_status
        args = dict(profile_id="esoterical_bigtreetech_manta_m8p_v20_usb_can_bridge",
                    profile_paths=[Path(__file__).resolve().parents[1] / "profiles"],
                    firmware_kind="klipper", communication="usb_to_canbus_bridge",
                    klipper_path="/klipper", kalico_path=None, katapult_path="/katapult",
                    usb_bootloader="usb-katapult_stm32h723xx_340039000D51313339373836-if00")
        with patch("mcu_update_manager.dfu_flash.source_for_target", return_value={"path": "/klipper"}):
            commands = dfu_flash(**args)["commands_preview"]
        self.assertIn(args["usb_bootloader"], commands[-1])
        self.assertIn("flashtool.py", commands[-1])
        self.assertNotIn("dfu-util", " ".join(commands))
        report = "Katapult Connected\nApplication Start: 0x8020000\nMCU type: stm32h723xx\nStatus Request Complete"
        build = {"processor": "STM32H723", "bootloader_offset": "128KiB"}
        verify_katapult_status(report, build)
        for bad in (report.replace("8020000", "8002000"), report.replace("h723", "g431")):
            with self.assertRaises(ValueError):
                verify_katapult_status(bad, build)

    def test_direct_dfu_leave_requires_successful_ordered_download(self):
        command = ["sudo", "dfu-util", "-R", "-d", "0483:df11", "-p", "1-1.2"]
        output = "File downloaded successfully\nSubmitting leave request...\ndfu-util: Error during download get_status\n"
        self.assertTrue(direct_dfu_leave_error(command, output))
        self.assertFalse(direct_dfu_leave_error(command, "Submitting leave request\nError during download get_status"))
        self.assertFalse(direct_dfu_leave_error(command, "Error during download get_status\nFile downloaded successfully\nSubmitting leave request"))
        self.assertFalse(direct_dfu_leave_error(["other", "-R"], output))

    def test_catalog_exposes_board_specific_bootloader_entry_steps(self):
        items = profile_catalog([Path(__file__).resolve().parents[1] / "profiles"])
        profile = next(item for item in items if item["id"] == "btt_ebb36_gen2_can")
        self.assertTrue(profile["initial_flash"]["physical_steps"])
        steps = profile["initial_flash"]["after_katapult_steps"]
        self.assertIn("Power off", steps[0])
        self.assertTrue(any("USB/CAN" in step for step in steps))

    def test_incomplete_profile_has_no_automatic_dfu_target(self):
        profile = HardwareProfile(
            id="placeholder", name="Unverified board", family="mainboard",
            build={"communication": "usb", "requires_esoterical_image_extraction": True},
            initial_flash={"method": "dfu_util", "dfu_vid_pid": "0483:df11"},
        )
        self.assertEqual(firmware_targets(profile), [])

    def test_manta_usb_can_bridge_only_offers_its_usb_katapult(self):
        items = profile_catalog([Path(__file__).resolve().parents[1] / "profiles"], can_bitrate="1000000")
        profile = next(item for item in items if item["id"] == "esoterical_bigtreetech_manta_m8p_v20_usb_can_bridge")
        self.assertEqual(profile["settings"]["klipper"]["communication"], "usb_to_canbus_bridge")
        self.assertEqual((profile["settings"]["klipper"]["can_rx_pin"], profile["settings"]["klipper"]["can_tx_pin"]), ("PD0", "PD1"))
        self.assertEqual([(t["kind"], t["communication"]) for t in profile["targets"]], [("katapult", "usb")])
        self.assertEqual(profile["targets"][0]["settings"]["communication"], "usb")
        steps = " ".join(profile["initial_flash"]["after_katapult_steps"])
        self.assertIn("Remove the BOOT jumper", steps)
        self.assertIn("Reconnect USB", steps)

    def test_all_catalog_targets_show_the_actual_build_configuration(self):
        from mcu_update_manager.profiles import load_profiles
        path = Path(__file__).resolve().parents[1] / "profiles"
        profiles = {profile.id: profile for profile in load_profiles([path])}
        catalog = profile_catalog([path], can_bitrate="500000")
        checked = 0
        for item in catalog:
            for target in item["targets"]:
                with self.subTest(profile=item["id"], target=target["label"]):
                    config = target_build_config(profiles[item["id"]], target["kind"], target["communication"], "500000")
                    self.assertEqual(target["settings"], profile_settings(config, can_bitrate="500000"))
                    checked += 1
        self.assertGreater(checked, 0)

    def test_stm32_disconnect_after_successful_download_is_not_a_flash_failure(self):
        output = "File downloaded successfully\nSubmitting leave request...\ndfu-util: Error during download get_status\n"

        self.assertTrue(
            benign_dfu_leave_error(
                ["make", "flash", "FLASH_DEVICE=0483:df11"],
                output,
            )
        )
        self.assertTrue(
            benign_update_leave_error(
                ["make", "flash", "FLASH_DEVICE=/dev/serial/by-id/usb-Klipper_TEST"],
                output,
            )
        )
        self.assertFalse(
            benign_dfu_leave_error(
                ["make", "flash", "FLASH_DEVICE=0483:df11"],
                "dfu-util: Error during download get_status",
            )
        )

    def test_flash_usb_leave_error_requires_complete_ordered_download(self):
        command = ["python3", "/home/pi/klipper/scripts/flash_usb.py", "-t", "stm32h723", "-d", "/dev/test", "-s", "0x8000000", "firmware.bin"]
        output = "File downloaded successfully\nSubmitting leave request...\ndfu-util: Error during download get_status\n"
        self.assertTrue(benign_update_leave_error(command, output))
        self.assertFalse(benign_update_leave_error(command, "dfu-util: Error during download get_status"))
        self.assertFalse(benign_update_leave_error(command, "Submitting leave request\nFile downloaded successfully\ndfu-util: Error during download get_status"))
        self.assertFalse(benign_update_leave_error(["python3", "/tmp/other.py", *command[2:]], output))

    def test_leave_error_requires_matching_running_mcu_version_and_chip(self):
        result = {"device": {"mcu_section": "mcu ouroboros", "detected_chip": "stm32h723xx"},
                  "flash": {"steps": [{"id": "verify_runtime", "status": "pending"}]}}
        manifest = {"firmware_source": {"current_version": "v1"}}
        payload = b'{"result":{"status":{"mcu ouroboros":{"mcu_version":"v1","mcu_constants":{"MCU":"stm32h723xx"}}}}}'
        with patch("mcu_update_manager.flash_firmware.urlopen", return_value=BytesIO(payload)), patch(
            "mcu_update_manager.flash_firmware.write_result"
        ), patch("mcu_update_manager.flash_firmware.append_log"):
            verify_usb_runtime(result, Path("result.json"), Path("flash.log"), "http://localhost:7125", manifest)
        self.assertEqual(result["flash"]["steps"][0]["status"], "done")

    def test_leave_error_does_not_accept_wrong_running_version(self):
        result = {"device": {"mcu_section": "mcu ouroboros", "detected_chip": "stm32h723xx"},
                  "flash": {"steps": [{"id": "verify_runtime", "status": "pending"}]}}
        payload = b'{"result":{"status":{"mcu ouroboros":{"mcu_version":"old","mcu_constants":{"MCU":"stm32h723xx"}}}}}'
        with patch("mcu_update_manager.flash_firmware.urlopen", return_value=BytesIO(payload)), patch(
            "mcu_update_manager.flash_firmware.write_result"
        ), patch("mcu_update_manager.flash_firmware.time.sleep"), patch(
            "mcu_update_manager.flash_firmware.time.monotonic", side_effect=[0, 0, 50]
        ):
            with self.assertRaisesRegex(RuntimeError, "could not be verified"):
                verify_usb_runtime(result, Path("result.json"), Path("flash.log"), "http://localhost:7125", {"firmware_source": {"current_version": "v1"}})
        self.assertEqual(result["flash"]["steps"][0]["status"], "failed")

    def test_profile_with_bootloader_only_offers_katapult_for_initial_dfu_flash(self):
        profile = HardwareProfile(
            id="board_with_katapult",
            name="Board with Katapult",
            family="toolhead",
            build={
                "architecture": "stm32",
                "processor": "STM32G0B1",
                "bootloader_offset": "8KiB",
                "communication": "usb",
                "can_rx_pin": "PB0",
                "can_tx_pin": "PB1",
            },
            bootloader={
                "architecture": "stm32",
                "processor": "STM32G0B1",
                "application_start_offset": "8KiB",
                "communication": "usb",
                "can_rx_pin": "PB0",
                "can_tx_pin": "PB1",
            },
            initial_flash={"method": "dfu_util", "dfu_vid_pid": "0483:df11"},
        )

        targets = firmware_targets(profile)

        self.assertEqual(
            targets,
            [
                {"kind": "katapult", "communication": "usb", "label": "Katapult (usb)"},
                {"kind": "katapult", "communication": "canbus", "label": "Katapult (CAN)"},
            ],
        )
        self.assertNotIn("klipper", {target["kind"] for target in targets})

    def test_profile_without_bootloader_can_offer_direct_klipper_dfu_flash(self):
        profile = HardwareProfile(
            id="board_without_katapult",
            name="Board without Katapult",
            family="mainboard",
            build={
                "architecture": "stm32", "processor": "STM32H723",
                "bootloader_offset": "No bootloader", "communication": "usb",
                "can_rx_pin": "PD0", "can_tx_pin": "PD1",
            },
            initial_flash={"method": "dfu_util", "dfu_vid_pid": "0483:df11"},
        )

        targets = firmware_targets(profile)

        self.assertEqual(
            targets,
            [
                {"kind": "klipper", "communication": "usb", "label": "Klipper (usb)"},
                {
                    "kind": "klipper",
                    "communication": "usb_to_canbus_bridge",
                    "label": "Klipper USB-CAN bridge",
                },
            ],
        )

    def test_sdcard_profile_has_no_automatic_dfu_target(self):
        profile = HardwareProfile(
            id="sdcard", name="SD-card board", family="mainboard",
            build={"architecture": "stm32", "processor": "STM32F407",
                   "bootloader_offset": "32KiB", "communication": "canbus"},
            bootloader={"architecture": "stm32", "processor": "STM32F407",
                        "application_start_offset": "32KiB", "communication": "usb"},
            initial_flash={"method": "sdcard"},
        )
        self.assertEqual(firmware_targets(profile), [])

    def test_direct_usb_update_uses_stable_serial_without_katapult(self):
        manifest = {
            "firmware_source": {"path": "/home/pi/klipper"},
            "build": {"generated_config": "/tmp/ouroboros.config"},
            "artifact": {"path": "/tmp/ouroboros.bin"},
        }
        serial = "/dev/serial/by-id/usb-Klipper_stm32h723xx_TEST-if00"

        steps = direct_usb_flash_steps(
            manifest, serial,
            {"processor": "STM32H723", "bootloader_offset": "No bootloader"},
            "/tmp/ouroboros.bin",
        )

        self.assertEqual([step["id"] for step in steps], ["stop_klipper", "flash_firmware", "verify_usb", "start_klipper"])
        self.assertIn(f"-d {serial}", steps[1]["command"])
        self.assertIn("-s 0x8000000 /tmp/ouroboros.bin", steps[1]["command"])
        self.assertNotIn("katapult", " ".join(step["command"] for step in steps).lower())

        validate_preflight(
            {
                "profile": {"flash_method": "klipper_make_flash_usb"},
                "preflight": {
                    "katapult": {"status": "not_required"},
                    "artifact": {"status": "ok"},
                    "manifest_checks": {"status": "ok"},
                },
            }
        )


if __name__ == "__main__":
    unittest.main()
