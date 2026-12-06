import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch
from mcu_update_manager.cartographer import (
    conversion_candidate, validate_conversion_request, read_usb_to_can_state,
    switch_cartographer_usb_to_can,
)


class ConversionTests(unittest.TestCase):
    def state(self):
        return {"status": "awaiting_can_reconnect", "conversion_id": "opaque-id",
                "expires_at": time.time() + 1800, "can_interface": "can1",
                "can_bitrate": "1000000", "usb_serial": "/dev/serial/by-id/usb-Cartographer_probe-if00",
                "baseline_uuids": ["aaaaaaaaaaaa"]}

    def test_only_unique_new_bootloader_on_original_interface_is_offered(self):
        node = lambda uuid, interface="can1": {"uuid": uuid, "application": "Katapult", "interface": interface}
        self.assertIsNone(conversion_candidate(self.state(), [node("aaaaaaaaaaaa")]))
        self.assertIsNone(conversion_candidate(self.state(), [node("bbbbbbbbbbbb", "can0")]))
        self.assertEqual(conversion_candidate(self.state(), [node("aaaaaaaaaaaa"), node("bbbbbbbbbbbb")]), "bbbbbbbbbbbb")
        self.assertIsNone(conversion_candidate(self.state(), [node("bbbbbbbbbbbb"), node("cccccccccccc")]))

    def test_forged_expired_replayed_and_mismatched_requests_are_rejected(self):
        state = self.state()
        args = (state, "opaque-id", "can1", "1000000", "bbbbbbbbbbbb")
        validate_conversion_request(*args)
        for candidate in (None, {**state, "expires_at": 0}, {**state, "conversion_id": "other"},
                          {**state, "can_interface": "can0"}, {**state, "can_bitrate": "500000"},
                          {**state, "status": "flashing"}):
            with self.subTest(state=candidate), self.assertRaises(ValueError):
                validate_conversion_request(candidate, *args[1:])
        with self.assertRaises(ValueError):
            validate_conversion_request(*args, serial="/dev/other")

    def test_old_or_expired_records_do_not_resume(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "cartographer/usb_to_can/state.json"
            path.parent.mkdir(parents=True)
            for state in ({"status": "awaiting_can_reconnect"}, {**self.state(), "expires_at": 0}, []):
                path.write_text(json.dumps(state))
                self.assertIsNone(read_usb_to_can_state(root))
            path.write_text(json.dumps(self.state()))
            self.assertIsNotNone(read_usb_to_can_state(root))

    def test_non_1m_deployer_is_refused_before_any_subprocess(self):
        with patch("mcu_update_manager.cartographer.subprocess.run") as run:
            with self.assertRaisesRegex(ValueError, "fixed at 1000000"):
                switch_cartographer_usb_to_can(cartographer_firmware_path=None,
                    device_serial="/dev/example", can_bitrate="500000", execute=True)
            run.assert_not_called()

    def test_phase_two_without_a_conversion_cannot_execute(self):
        with patch("mcu_update_manager.cartographer.read_usb_to_can_state", return_value=None), patch(
                "mcu_update_manager.cartographer.subprocess.run") as run:
            with self.assertRaises(ValueError):
                switch_cartographer_usb_to_can(cartographer_firmware_path=None, phase="flash_can",
                    canbus_uuid="bbbbbbbbbbbb", execute=True)
            run.assert_not_called()

    def test_status_never_confirms_or_infers_chip_for_a_candidate(self):
        from mcu_update_manager.status import append_pending_usb_to_can_device
        discovery = {"devices": [], "can_nodes": [
            {"uuid": "bbbbbbbbbbbb", "interface": "can1", "application": "Katapult"}]}
        with patch("mcu_update_manager.status.read_usb_to_can_state", return_value=self.state()), patch(
                "mcu_update_manager.status.inspect_cartographer_device", return_value=None):
            append_pending_usb_to_can_device(discovery, {}, cartographer_firmware_path=None,
                can_bitrate="1000000", build_root="builds")
        candidate = discovery["devices"][0]
        self.assertEqual(candidate["confirmation_status"], "needs_confirmation")
        self.assertIsNone(candidate["confirmed_profile"])
        self.assertIsNone(candidate["detected_chip"])
        self.assertEqual(candidate["workflow"]["conversion_id"], "opaque-id")
