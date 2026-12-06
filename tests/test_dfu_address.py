import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from mcu_update_manager.dfu_flash import command_plan, stm32_image_address, verify_stm32_image
from mcu_update_manager.profiles import HardwareProfile


class DfuAddressTests(unittest.TestCase):
    def profile(self, offset="32KiB"):
        return HardwareProfile(id="test", name="Test", family="mainboard",
            build={"architecture": "stm32", "bootloader_offset": offset},
            bootloader={"architecture": "stm32", "application_start_offset": "32KiB"},
            initial_flash={"method": "dfu_util", "dfu_vid_pid": "0483:df11"})

    def command(self, kind, offset="32KiB"):
        return command_plan("/source", Path("/config"), self.profile(offset), kind, "usb", Path("/image.bin"))[-1]

    def test_application_uses_offset_and_never_mass_erases(self):
        for offset, address in (("No bootloader", 0x08000000), ("8KiB", 0x08002000),
                                ("32KiB", 0x08008000), ("128KiB", 0x08020000)):
            command = self.command("klipper", offset)
            self.assertEqual(command[command.index("-s") + 1], f"{hex(address)}:leave")
            self.assertNotIn("mass-erase", " ".join(command))

    def test_bootloader_is_explicitly_written_at_flash_base(self):
        command = self.command("katapult")
        self.assertEqual(command[command.index("-s") + 1], "0x8000000:mass-erase:force:leave")

    def test_unknown_application_offset_is_rejected(self):
        for offset in (None, "", "33KiB", "{{ offset }}"):
            with self.assertRaises(ValueError):
                stm32_image_address(self.profile(offset), "klipper")

    def elf(self, address, payload=b"vectors-and-code"):
        data = bytearray(256 + len(payload))
        data[:7] = b"\x7fELF\x01\x01\x01"
        struct.pack_into("<H", data, 18, 40)
        struct.pack_into("<I", data, 28, 52)
        struct.pack_into("<HH", data, 42, 32, 1)
        struct.pack_into("<8I", data, 52, 1, 256, address, address, len(payload), len(payload), 5, 4)
        data[256:] = payload
        return data

    def test_matching_binary_and_elf_address_are_required(self):
        with TemporaryDirectory() as root:
            elf, binary = Path(root) / "firmware.elf", Path(root) / "firmware.bin"
            elf.write_bytes(self.elf(0x08008000))
            binary.write_bytes(b"vectors-and-code")
            verify_stm32_image(elf, binary, 0x08008000)
            with self.assertRaises(ValueError):
                verify_stm32_image(elf, binary, 0x08000000)
            binary.write_bytes(b"wrong-image")
            with self.assertRaises(ValueError):
                verify_stm32_image(elf, binary, 0x08008000)

    def test_truncated_elf_is_rejected(self):
        with TemporaryDirectory() as root:
            elf, binary = Path(root) / "firmware.elf", Path(root) / "firmware.bin"
            binary.write_bytes(b"vectors-and-code")
            for data in (b"", self.elf(0x08008000)[:70], b"not-an-ELF"):
                elf.write_bytes(data)
                with self.assertRaises(ValueError):
                    verify_stm32_image(elf, binary, 0x08008000)
