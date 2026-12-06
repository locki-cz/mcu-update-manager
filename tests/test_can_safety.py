import json
import subprocess
import unittest
from unittest.mock import patch
from unittest.mock import AsyncMock
from pathlib import Path
from tempfile import TemporaryDirectory
from mcu_update_manager.can_safety import interface_bitrate, require_device_bitrate


class CanSafetyTests(unittest.TestCase):
    def test_artifact_manifest_records_rendered_bitrate(self):
        from mcu_update_manager.build_firmware import create_artifact_manifest
        manifest = create_artifact_manifest({"profile": {"build": {"can_bitrate": "500000"}}})
        self.assertEqual(manifest["build"]["can_bitrate"], "500000")

    def result(self, bitrate=500000, flags=None):
        return subprocess.CompletedProcess([], 0, stdout=json.dumps([{
            "ifname": "can1", "flags": ["UP"] if flags is None else flags,
            "linkinfo": {"info_kind": "can", "info_data": {"bittiming": {"bitrate": bitrate}}}
        }]))

    def test_selected_interface_bitrate_is_used(self):
        with patch("mcu_update_manager.can_safety.subprocess.run", return_value=self.result()) as run:
            self.assertEqual(interface_bitrate("can1"), "500000")
            self.assertEqual(run.call_args.args[0][-1], "can1")
            require_device_bitrate({"transport": "can", "can_interface": "can1"}, "500000")
            for expected in ("1000000", None):
                with self.assertRaises(ValueError):
                    require_device_bitrate({"transport": "can", "can_interface": "can1"}, expected)

    def test_unavailable_or_unverifiable_interface_blocks(self):
        for result in (self.result(flags=[]), self.result(bitrate=None)):
            with patch("mcu_update_manager.can_safety.subprocess.run", return_value=result):
                with self.assertRaises(ValueError):
                    interface_bitrate("can1")
        with self.assertRaises(ValueError):
            interface_bitrate("../can0")


class CanBuildHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_build_uses_selected_interface_not_global_default(self):
        from mcu_update_manager.moonraker_component import MCUUpdateManagerComponent
        component = MCUUpdateManagerComponent.__new__(MCUUpdateManagerComponent)
        component.can_bitrate = "1000000"
        for field in ("devices_path", "klipper_path", "kalico_path", "build_root", "artifact_root"):
            setattr(component, field, field)
        component._base_command = lambda: ["python", "-m", "mcu_update_manager.cli"]
        component._profile_args = lambda: []
        component._start_operation = AsyncMock(return_value={})
        request = type("Request", (), {"get_str": lambda self, key, default=None: {"device_id": "probe"}.get(key, default)})()
        with TemporaryDirectory() as root:
            path = Path(root) / "discovery.json"
            path.write_text(json.dumps({"devices": [{"id": "probe", "transport": "can", "can_interface": "can1"}]}))
            component._ensure_discovery = AsyncMock(return_value=path)
            with patch("mcu_update_manager.moonraker_component.interface_bitrate", return_value="500000") as bitrate:
                await component._handle_build(request)
            bitrate.assert_called_once_with("can1")
        command = component._start_operation.call_args.args[2]
        self.assertEqual(command[command.index("--can-bitrate") + 1], "500000")
