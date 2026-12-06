from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mcu_update_manager.custom_profiles import profile_fields, save_custom_profile
from mcu_update_manager.dfu_flash import generate_katapult_dot_config, profile_catalog, profile_settings
from mcu_update_manager.hardware_options import processor_options
from mcu_update_manager.prepare_build import generate_klipper_dot_config
from mcu_update_manager.profiles import automatic_build_ready, load_profiles, load_simple_yaml
from mcu_update_manager.status import device_actions


CATALOG = Path(__file__).resolve().parents[1] / "profiles"


class ProfileCatalogAuditTest(unittest.TestCase):
    def test_explicit_ezflash_guides_include_revision_specific_steps(self) -> None:
        profiles = {profile.id: profile for profile in load_profiles([CATALOG])}
        ids = (
            "mellow_fly_dp5_can", "btt_ebb36_v12_can", "mellow_fly_sht36_can",
            "mellow_fly_sht42_can", "mellow_fly_sht36_v2_stm32f072_can",
            "mellow_fly_sht36_v2_gd32f103_can", "mellow_fly_sb2040_v1_can",
            "mellow_fly_sb2040_v2_can", "mellow_fly_sb2040_v2_usb",
        )
        for profile_id in ids:
            with self.subTest(profile=profile_id):
                self.assertTrue(profiles[profile_id].initial_flash.get("physical_steps"))
                self.assertTrue(profiles[profile_id].source)
        self.assertFalse(automatic_build_ready(profiles["mellow_fly_sht36_v2_gd32f103_can"].build))

    def test_incomplete_d5p_profiles_expose_guides_without_automatic_flash(self) -> None:
        catalog = {item["id"]: item for item in profile_catalog([CATALOG])}
        for profile_id in (
            "esoterical_can_mainboard_mellow_fly_d5p", "esoterical_usb_mainboard_mellow_fly_d5p",
            "esoterical_can_mainboard_mks_monster8_v2", "esoterical_usb_mainboard_mks_monster8_v2",
            "esoterical_can_mainboard_ldo_leviathan_v1_2", "esoterical_usb_mainboard_ldo_leviathan_v1_2",
            "esoterical_can_mainboard_ldo_leviathan_v1_3", "esoterical_usb_mainboard_ldo_leviathan_v1_3",
            "esoterical_can_mainboard_bigtreetech_octopus_x7_troodon", "esoterical_usb_mainboard_bigtreetech_octopus_x7_troodon",
        ):
            with self.subTest(profile=profile_id):
                profile = catalog[profile_id]
                self.assertTrue(profile["initial_flash"]["physical_steps"])
                self.assertTrue(profile["settings"]["sources"])
                self.assertFalse(profile["supports_dfu"])
                self.assertFalse(profile["verification"]["ready"])
                self.assertEqual(profile["targets"], [])

    def test_new_documentation_only_guides_remain_non_flashable(self) -> None:
        catalog = {item["id"]: item for item in profile_catalog([CATALOG])}
        ids = (
            "esoterical_can_mainboard_mellow_fly_micro4",
            "esoterical_can_toolhead_bigtreetech_ebb42_v1_2", "esoterical_can_toolhead_bigtreetech_mmb_v20",
            "esoterical_usb_toolhead_ldo_nitehawk36", "esoterical_usb_toolhead_ldo_nitehawk_sb",
            "esoterical_can_toolhead_bigtreetech_eddy_duo", "esoterical_can_toolhead_bigtreetech_sb2209_rp2040",
            "esoterical_can_toolhead_mks_thr36_v10", "esoterical_can_mainboard_mellow_fly_super8",
            "esoterical_usb_mainboard_mellow_fly_super8", "esoterical_can_toolhead_fysetc_pitb_v10",
            "esoterical_usb_toolhead_fysetc_pitb_v10", "esoterical_can_toolhead_fysetc_pitb_v20",
            "esoterical_usb_toolhead_fysetc_pitb_v20",
            "fysetc_chameleon_x5", "fysetc_sb_combo_v2", "esoterical_usb_toolhead_fysetc_sb_combo_v2",
            "esoterical_usb_toolhead_bigtreetech_eddy", "esoterical_usb_toolhead_bigtreetech_sb2209_usb",
            "btt_ebb_sb2209_usb_v10", "btt_ebb36_gen2_catalog", "btt_ebb42_gen2_catalog",
            "esoterical_can_toolhead_afc_lite_for_boxturtle", "esoterical_usb_toolhead_afc_lite_for_boxturtle",
            "esoterical_can_toolhead_afc_pro", "esoterical_can_toolhead_dragondinghy",
            "esoterical_usb_toolhead_dragondinghy", "esoterical_can_toolhead_mellow_fly_sb2040v3",
            "esoterical_can_toolhead_mellow_fly_ercf",
        )
        for profile_id in ids:
            with self.subTest(profile=profile_id):
                profile = catalog[profile_id]
                self.assertTrue(profile["initial_flash"]["physical_steps"])
                self.assertTrue(profile["settings"]["sources"])
                self.assertFalse(profile["supports_dfu"])
                self.assertFalse(profile["verification"]["ready"])
                self.assertFalse(profile["targets"])

    def test_catalog_has_one_profile_per_role_vendor_board_file(self) -> None:
        profiles = load_profiles([CATALOG])
        self.assertGreaterEqual(len(profiles), 181)
        self.assertEqual(len({profile.id.casefold() for profile in profiles}), len(profiles))
        for profile in profiles:
            with self.subTest(profile=profile.id):
                path = Path(profile.path).relative_to(CATALOG)
                self.assertEqual(len(path.parts), 4)
                self.assertEqual(path.name, f"{profile.id}.yaml")
                self.assertNotIn("profiles", load_simple_yaml(profile.path))

    def test_catalog_displays_configured_can_bitrate_without_template(self) -> None:
        catalog = {item["id"]: item for item in profile_catalog([CATALOG], can_bitrate="500000")}
        item = catalog["btt_ebb36_gen2_can"]
        self.assertEqual(item["settings"]["klipper"]["can_bitrate"], "500000")
        self.assertEqual(profile_settings({"can_bitrate": "{{ can_bitrate }}"})["can_bitrate"], "Unknown")
        self.assertEqual(profile_settings({"can_bitrate": "250000"}, can_bitrate="500000")["can_bitrate"], "250000")

    def test_every_ready_catalog_profile_has_supported_menu_and_copyable_template(self) -> None:
        profiles = load_profiles([CATALOG])
        options = processor_options()
        self.assertGreaterEqual(len(profiles), 181)
        ready = 0
        with TemporaryDirectory() as temp:
            custom = Path(temp)
            for profile in profiles:
                with self.subTest(profile=profile.id):
                    build_ready = automatic_build_ready(profile.build)
                    boot_ready = automatic_build_ready(profile.bootloader)
                    if build_ready:
                        ready += 1
                        fields = profile_fields(profile)
                        processor = options[fields["processor"]]
                        self.assertEqual(fields["architecture"], processor["architecture"])
                        self.assertIn(fields["chip"], processor["chips"])
                        self.assertIn(fields["bootloader_offset"], processor["offsets"])
                        self.assertIn(fields["communication"], processor["communications"])
                        if fields["communication"] != "usb":
                            pair = f"{fields['can_rx_pin']}/{fields['can_tx_pin']}"
                            choices = processor["bridge_can"] if fields["communication"] == "usb_to_canbus_bridge" else processor["can"]
                            self.assertIn(pair, choices)
                        config = generate_klipper_dot_config(profile.build)
                        self.assertIn("CONFIG_MACH_", config)
                        fields["name"] = f"Audit {profile.id}"
                        save_custom_profile([CATALOG, custom], custom, fields, template_id=profile.id)
                    if boot_ready:
                        config = generate_katapult_dot_config(profile.bootloader)
                        self.assertNotIn("CONFIG_FLASH_APPLICATION_ADDRESS=", config)
                        if profile.bootloader.get("architecture") == "stm32":
                            self.assertIn("CONFIG_STM32_APP_START_", config)
        self.assertEqual(ready, 44)

    def test_catalog_exposes_incomplete_templates_without_offering_dfu_for_sdcard(self) -> None:
        with TemporaryDirectory() as temp:
            catalog = profile_catalog([CATALOG], temp)
        self.assertEqual(len(catalog), 181)
        self.assertEqual(sum(bool(item["supports_klipper"]) for item in catalog), 44)
        self.assertEqual(sum(bool(item["custom_template"]) for item in catalog), 69)
        sdcard = next(item for item in catalog if item["id"] == "mellow_fly_super8_can")
        self.assertFalse(sdcard["supports_dfu"])
        self.assertEqual(sdcard["targets"], [])
        for item in catalog:
            with self.subTest(profile=item["id"]):
                if not item["supports_katapult"]:
                    self.assertNotIn("katapult", {target["kind"] for target in item["targets"]})

    def test_esoterical_sht36_and_sht42_match_published_can_menu(self) -> None:
        profiles = {profile.id: profile for profile in load_profiles([CATALOG])}
        for name in ("mellow_fly_sht36_can", "mellow_fly_sht42_can"):
            with self.subTest(profile=name):
                profile = profiles[name]
                for settings in (profile.build, profile.bootloader):
                    self.assertEqual((settings["can_rx_pin"], settings["can_tx_pin"]), ("PB8", "PB9"))
                    self.assertEqual(settings["clock_reference"], "8MHz crystal")
                self.assertIn("CONFIG_STM32_MMENU_CANBUS_PB8_PB9=y", generate_klipper_dot_config(profile.build))
                self.assertIn("CONFIG_STM32_MMENU_CANBUS_PB8_PB9=y", generate_katapult_dot_config(profile.bootloader))

    def test_esoterical_ebb_gen2_usb_menu(self) -> None:
        profiles = {profile.id: profile for profile in load_profiles([CATALOG])}
        for name in ("btt_ebb36_gen2_usb", "btt_ebb42_gen2_usb"):
            with self.subTest(profile=name):
                profile = profiles[name]
                self.assertEqual(profile.build["usb_pins"], "PA11/PA12")
                self.assertEqual(profile.bootloader["usb_pins"], "PA11/PA12")
                self.assertEqual(profile.bootloader["status_led_pin"], "PA2")
                self.assertIn('CONFIG_STATUS_LED_PIN="PA2"', generate_katapult_dot_config(profile.bootloader))

    def test_nitehawk36_records_ldo_configuration_without_enabling_flash(self) -> None:
        profiles = {profile.id: profile for profile in load_profiles([CATALOG])}
        profile = profiles["esoterical_usb_toolhead_ldo_nitehawk36"]
        self.assertEqual(profile.build["processor"], "RP2040")
        self.assertEqual(profile.build["bootloader_offset"], "16KiB")
        self.assertEqual(profile.build["communication"], "usb")
        self.assertEqual(profile.bootloader["status_led_pin"], "!gpio8")
        self.assertFalse(automatic_build_ready(profile.build))
        self.assertFalse(automatic_build_ready(profile.bootloader))

    def test_partial_source_values_do_not_enable_automatic_flashing(self) -> None:
        profiles = {profile.id: profile for profile in load_profiles([CATALOG])}
        expected = {
            "esoterical_can_mainboard_mellow_fly_micro4": ("RP2040", "usb_to_canbus_bridge"),
            "esoterical_can_toolhead_bigtreetech_ebb42_v1_2": ("STM32G0B1", "canbus"),
            "esoterical_usb_toolhead_bigtreetech_sb2209_usb": ("RP2040", "usb"),
            "btt_ebb_sb2209_usb_v10": ("RP2040", "usb"),
            "fysetc_sb_combo_v2": ("STM32F072", "canbus"),
            "esoterical_usb_toolhead_fysetc_sb_combo_v2": ("STM32F072", "usb"),
            "esoterical_can_toolhead_mks_thr36_v10": ("RP2040", "canbus"),
            "esoterical_usb_toolhead_bigtreetech_eddy": ("RP2040", "usb"),
            "esoterical_can_toolhead_bigtreetech_eddy_duo": ("RP2040", "canbus"),
            "esoterical_can_toolhead_fysetc_pitb_v10": ("RP2040", "canbus"),
            "esoterical_usb_toolhead_fysetc_pitb_v10": ("RP2040", "usb"),
            "esoterical_can_toolhead_fysetc_pitb_v20": ("RP2040", "canbus"),
            "esoterical_usb_toolhead_fysetc_pitb_v20": ("RP2040", "usb"),
        }
        for profile_id, (processor, communication) in expected.items():
            with self.subTest(profile=profile_id):
                profile = profiles[profile_id]
                self.assertEqual(profile.build.get("processor"), processor)
                self.assertEqual(profile.build.get("communication"), communication)
                self.assertFalse(automatic_build_ready(profile.build))

    def test_unverified_can_profile_does_not_offer_flash(self) -> None:
        profiles = {profile.id: profile for profile in load_profiles([CATALOG])}
        device = {"id": "erb", "transport": "can", "canbus_uuid": "123456789abc"}
        confirmed = {"confirmed_profile": "mellow_fly_sht36_v2_gd32f103_can"}
        self.assertFalse(device_actions(device, confirmed, profiles["mellow_fly_sht36_v2_gd32f103_can"])["can_flash"])
        self.assertTrue(device_actions(device, confirmed, profiles["mellow_fly_sht36_can"])["can_flash"])

    def test_catalog_exposes_settings_and_reason_for_unverified_profile(self) -> None:
        catalog = {item["id"]: item for item in profile_catalog([CATALOG])}
        incomplete = next(item for item in catalog.values() if item["verification"]["reasons"]
                          and any("source images" in reason for reason in item["verification"]["reasons"]))
        self.assertFalse(incomplete["verification"]["ready"])
        self.assertFalse(incomplete["supports_klipper"])
        self.assertIsInstance(incomplete["settings"]["klipper"], dict)
        self.assertTrue(incomplete["settings"]["sources"])

        ready = catalog["mellow_fly_sht36_can"]
        self.assertTrue(ready["verification"]["ready"])
        self.assertEqual(ready["settings"]["klipper"]["can_rx_pin"], "PB8")
        self.assertEqual(ready["settings"]["katapult"]["can_tx_pin"], "PB9")
        self.assertEqual(ready["settings"]["update_method"], "can_katapult")


if __name__ == "__main__":
    unittest.main()
