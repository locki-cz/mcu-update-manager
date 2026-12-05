import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("audit_ezflash_guides", ROOT / "tools" / "audit_ezflash_guides.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class AuditTest(unittest.TestCase):
    def test_audit_does_not_claim_hardware_compatibility(self):
        catalogue = {"Toolheads": {"BigTreeTech": {"EBB36": {
            "EBB36 v1.2": {"mcu": {"mcu": "STM32G0B1"}, "instructions": {"bootrom_entry": "BOOT"}},
            "EBB36 unknown": {"mcu": {"mcu": "unknown"}},
        }}}}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "boards.json"
            path.write_text(json.dumps(catalogue), encoding="utf-8")
            report = audit.generate(path)
        self.assertIn("EZFlash variants processed: 2", report)
        self.assertIn("not verified equivalence", report)
        self.assertIn("board name only: review variant", report)
        self.assertIn("| missing |", report)


if __name__ == "__main__":
    unittest.main()
