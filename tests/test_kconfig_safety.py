import unittest
from mcu_update_manager.kconfig_validation import parse_config, require_assignments
from mcu_update_manager.prepare_build import generate_klipper_dot_config
from mcu_update_manager.dfu_flash import generate_katapult_dot_config


class KconfigSafetyTests(unittest.TestCase):
    def build(self):
        return {"architecture": "stm32", "processor": "STM32G0B1", "clock_reference": "8MHz crystal",
                "bootloader_offset": "8KiB", "communication": "usb", "usb_pins": "PA11/PA12",
                "application_start_offset": "8KiB", "status_led_pin": "PA2", "support_double_click_reset": True}

    def test_unknown_values_cannot_silently_select_defaults(self):
        for key, value in (("architecture", "unknown"), ("processor", "STM32XYZ"),
                           ("clock_reference", "13MHz crystal"), ("bootloader_offset", "33KiB"),
                           ("communication", "serial-whatever"), ("usb_pins", "PB1/PB2")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                generate_klipper_dot_config({**self.build(), key: value})

    def test_comments_prefixes_and_conflicts_are_not_valid_assignments(self):
        requested = "CONFIG_CANBUS_FREQUENCY=1000000"
        for actual in ("# CONFIG_CANBUS_FREQUENCY=1000000", "CONFIG_CANBUS_FREQUENCY=10000000",
                       "CONFIG_CANBUS_FREQUENCY=1000000\nCONFIG_CANBUS_FREQUENCY=500000"):
            with self.subTest(actual=actual), self.assertRaises(ValueError):
                require_assignments(requested, actual)
        require_assignments("CONFIG_USB=n", "# CONFIG_USB is not set")

    def test_katapult_has_its_own_symbols_and_no_klipper_uuid_option(self):
        config = generate_katapult_dot_config(self.build())
        values = parse_config(config)
        self.assertEqual(values["CONFIG_ENABLE_LED"], "y")
        self.assertEqual(values["CONFIG_ENABLE_DOUBLE_RESET"], "y")
        self.assertEqual(values["CONFIG_STM32_FLASH_START_0000"], "y")
        self.assertEqual(values["CONFIG_STM32_APP_START_2000"], "y")
        self.assertNotIn("CONFIG_STATUS_LED", values)
        self.assertNotIn("CONFIG_DOUBLE_RESET", values)
        self.assertNotIn("CONFIG_CAN_UUID_USE_CHIPID", values)
