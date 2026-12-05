import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("install_safety", Path(__file__).parents[1] / "scripts" / "install_safety.py")
install_safety = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install_safety)


class InstallSafetyTest(unittest.TestCase):
    def test_manager_registration_is_required_and_matches_installation(self):
        registration = {"type": "git_repo", "channel": "dev", "primary_branch": "main",
                        "path": "~/mcu-update-manager",
                        "origin": "https://github.com/locki-cz/mcu-update-manager.git"}
        install_safety.verify_manager_registration({"update_manager mcu_update_manager": registration})
        install_safety.verify_manager_registration({"update_manager mcu-update-manager": registration})
        with self.assertRaises(ValueError):
            install_safety.verify_manager_registration({})
        with self.assertRaises(ValueError):
            install_safety.verify_manager_registration({"update_manager mcu_update_manager": {**registration, "path": "~/other"}})

    def test_unused_cartographer_does_not_require_installation(self):
        with patch.object(install_safety, "request", side_effect=[
            {"api_version": 1, "mcus": []},
            {"status": {"configfile": {"settings": {}}}},
        ]):
            install_safety.report_cartographer()

    def test_disconnected_but_configured_cartographer_requires_dependencies(self):
        with patch.object(install_safety, "request", side_effect=[
            {"api_version": 1, "mcus": []},
            {"status": {"configfile": {"settings": {"scanner": {"sensor": "cartographer"}}}}},
            {"config": {}},
        ]):
            with self.assertRaisesRegex(ValueError, "firmware repository update registration is missing"):
                install_safety.report_cartographer()

    def test_cartographer_detection_uses_reported_firmware(self):
        status = {"api_version": 1, "mcus": [
            {"name": "probe", "running_version": "CARTOGRAPHER v4 6.2.0"},
            {"name": "cartographer", "running_version": None},
            {"name": "mcu", "running_version": "v0.12.0"},
        ]}
        self.assertEqual([entry["name"] for entry in install_safety.cartographer_devices(status)], ["probe"])

    def test_cartographer_detection_rejects_invalid_inventory(self):
        with self.assertRaises(ValueError):
            install_safety.cartographer_devices({"api_version": 1, "mcus": None})

    def responses(self, state="standby", agents=None, run=None):
        printer = {"status": {"print_stats": {"state": state}}}
        extensions = {"agents": agents if agents is not None else [{"name": "aldis"}]}
        status = {"api_version": 1, "mcus": [], "run": run}
        return [printer, {"job": None}, extensions, status]

    def test_connected_idle_agent_is_accepted(self):
        with patch.object(install_safety, "request", side_effect=self.responses(run={"state": "finished"})):
            self.assertTrue(install_safety.check_printer_and_agent())

    def test_absent_agent_is_detected(self):
        with patch.object(install_safety, "request", side_effect=self.responses(agents=[])):
            self.assertFalse(install_safety.check_printer_and_agent())

    def test_printing_paused_or_unknown_blocks_installation(self):
        for state in ("printing", "paused", "unknown", None):
            with self.subTest(state=state), patch.object(install_safety, "request", side_effect=self.responses(state=state)):
                with self.assertRaises(ValueError):
                    install_safety.check_printer_and_agent()

    def test_running_or_unrecognized_agent_job_blocks_installation(self):
        for state in ("running", "unexpected"):
            with self.subTest(state=state), patch.object(install_safety, "request", side_effect=self.responses(run={"state": state})):
                with self.assertRaises(ValueError):
                    install_safety.check_printer_and_agent()

    def test_manager_job_blocks_installation(self):
        values = self.responses()
        values[1] = {"job": {"status": "running"}}
        with patch.object(install_safety, "request", side_effect=values):
            with self.assertRaisesRegex(ValueError, "currently running"):
                install_safety.check_printer_and_agent()

    def test_invalid_agent_status_blocks_installation(self):
        values = self.responses()
        values[-1] = {"api_version": 2, "mcus": []}
        with patch.object(install_safety, "request", side_effect=values):
            with self.assertRaises(ValueError):
                install_safety.check_printer_and_agent()


if __name__ == "__main__":
    unittest.main()
