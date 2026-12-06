from pathlib import Path
import unittest
from unittest.mock import patch
from mcu_update_manager.cartographer_usb import select_on_port, verify_status, update


class CartographerUsbTests(unittest.TestCase):
    def run_reenumeration(self, bad_offset=False, moved_port=False):
        original = '/dev/serial/by-id/usb-Cartographer_probe'
        unrelated = Path('/dev/serial/by-id/aaa-katapult_other')
        selected = Path('/dev/serial/by-id/zzz-katapult_probe')
        port = Path('/usb/1-1.2')
        status_checked = False
        calls = []
        def locate(serial):
            if str(serial) == str(unrelated):
                return Path('/usb/1-1.1')
            if str(serial) == str(selected) and status_checked and moved_port:
                return Path('/usb/1-1.3')
            return port
        def run(command, **kwargs):
            nonlocal status_checked
            calls.append(command)
            if '-s' in command:
                status_checked = True
                address = '0x8020000' if bad_offset else '0x8002000'
                return f'Katapult Connected\nMCU type: stm32g431xx\nApplication Start: {address}\nStatus Request Complete'
            return 'Verification Complete\nProgramming Complete'
        with patch.object(Path, 'glob', return_value=iter([unrelated, selected])), \
             patch('mcu_update_manager.cartographer_usb.usb_port', side_effect=locate), \
             patch('mcu_update_manager.cartographer_usb.select_on_port', side_effect=lambda paths, target: select_on_port(paths, target, locate)), \
             patch('mcu_update_manager.cartographer_usb.run', side_effect=run):
            try:
                update(original, 'CartographerV4_6.2.0_USB_full_8kib_offset.bin', 'stm32g431xx', 'python', 'flashtool', '/klipper')
            except ValueError:
                if not (bad_offset or moved_port):
                    raise
        return calls, str(selected)

    def test_complete_reenumeration_writes_only_the_selected_physical_probe(self):
        calls, selected = self.run_reenumeration()
        writes = [command for command in calls if '-f' in command]
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0][writes[0].index('-d') + 1], selected)
        self.assertEqual(writes[0][writes[0].index('-f') + 1], 'CartographerV4_6.2.0_USB_full_8kib_offset.bin')

    def test_reenumerated_wrong_offset_is_never_written(self):
        calls, _ = self.run_reenumeration(bad_offset=True)
        self.assertFalse(any('-f' in command for command in calls))

    def test_port_change_after_status_is_never_written(self):
        calls, _ = self.run_reenumeration(moved_port=True)
        self.assertFalse(any('-f' in command for command in calls))

    def test_existing_unrelated_katapult_is_never_selected(self):
        ports = {"first": Path("/usb/1-1.1"), "probe": Path("/usb/1-1.2")}
        self.assertEqual(select_on_port(ports, Path("/usb/1-1.2"), ports.__getitem__), "probe")
        self.assertIsNone(select_on_port(["first"], Path("/usb/1-1.2"), ports.__getitem__))

    def test_multiple_candidates_on_target_port_are_refused(self):
        with self.assertRaises(ValueError):
            select_on_port(["a", "b"], Path("/usb/target"), lambda _: Path("/usb/target"))

    def test_status_requires_matching_processor_and_application_address(self):
        output = "Katapult Connected\nMCU type: stm32g431xx\nApplication Start: 0x8002000\nStatus Request Complete"
        firmware = "CartographerV4_6.2.0_USB_full_8kib_offset.bin"
        verify_status(output, "stm32g431xx", firmware)
        for bad in (output.replace("g431", "h723"), output.replace("8002000", "8020000"), "unrelated output"):
            with self.assertRaises(ValueError):
                verify_status(bad, "stm32g431xx", firmware)
        with self.assertRaises(ValueError):
            verify_status(output, "stm32g431xx", "unknown-offset.bin")
