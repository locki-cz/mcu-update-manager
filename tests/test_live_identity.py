import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from mcu_update_manager.devices import apply_confirmed_device, confirm_device, require_live_identity


class LiveIdentityTests(unittest.TestCase):
    def device(self):
        return {"id": "mcu", "transport": "can", "canbus_uuid": "abcdef123456",
                "can_interface": "can1", "detected_chip": "stm32h723xx"}

    def confirmed(self):
        return {**self.device(), "confirmed_profile": "profile", "confirmed_by_user": True}

    def test_saved_identity_cannot_override_a_new_live_target(self):
        require_live_identity(self.device(), self.confirmed())
        for key, value in (("canbus_uuid", "123456abcdef"), ("can_interface", "can0"),
                           ("transport", "usb"), ("detected_chip", "stm32g431xx")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                require_live_identity({**self.device(), key: value}, self.confirmed())
        for value in (False, None, "true"):
            with self.assertRaises(ValueError):
                require_live_identity(self.device(), {**self.confirmed(), "confirmed_by_user": value})

    def test_discovery_does_not_show_mismatched_target_as_confirmed(self):
        device = {**self.device(), "can_interface": "can0"}
        apply_confirmed_device(device, self.confirmed())
        self.assertEqual(device["confirmation_status"], "needs_confirmation")
        self.assertEqual(device["can_interface"], "can0")

    def test_stale_dfu_confirmation_never_applies_or_persists(self):
        device = {"id": "dfu_001_005_0483_df11", "transport": "dfu"}
        apply_confirmed_device(device, {**device, "confirmed_by_user": True, "confirmed_profile": "old_board"})
        self.assertIsNone(device["confirmed_profile"])
        self.assertFalse(device["confirmed_by_user"])
        with TemporaryDirectory() as root:
            discovery = Path(root) / "discovery.json"
            devices = Path(root) / "devices.yaml"
            discovery.write_text(json.dumps({"devices": [device]}))
            with self.assertRaises(ValueError):
                confirm_device(devices, discovery, device["id"], "new_board")
            self.assertFalse(devices.exists())
