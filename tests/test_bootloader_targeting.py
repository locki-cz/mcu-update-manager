import hashlib
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from mcu_update_manager.dfu_flash import bootsel_target_command, verify_rp2040_uf2, verify_bootsel_transfer
from mcu_update_manager.flash_firmware import verify_can_image_address
from mcu_update_manager.flash_plan import katapult_status_command
from mcu_update_manager.cartographer import cartographer_probe_version, select_vendor_firmware, version_options, CartographerFirmware


class BootloaderTargetingTests(unittest.TestCase):
    def test_status_uses_the_same_selected_image_and_device_as_the_write(self):
        for target in (["-i", "can0", "-u", "5a66cbaa9878"], ["-d", "/dev/serial/by-id/usb-katapult_ebb-if00"]):
            command = ["python", "/katapult/scripts/flashtool.py", *target, "-f", "/builds/ebb/job with spaces/klipper.bin"]
            original = command[:]
            status = katapult_status_command(command)
            self.assertEqual(status, [*original, "-s"])
            self.assertEqual(command, original)
            self.assertEqual(status[status.index("-f") + 1], "/builds/ebb/job with spaces/klipper.bin")
            self.assertNotIn("~/klipper/out/klipper.bin", status)

    def test_status_never_uses_an_implicit_or_ambiguous_binary(self):
        for arguments in ([], ["-f"], ["-f", "-u", "abc"], ["-f", ""],
                          ["-f", "one.bin", "-f", "two.bin"], ["-f", "one.bin", "-r"]):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                katapult_status_command(["python", "flashtool.py", *arguments])

    def test_bootsel_zero_exit_without_a_target_is_not_a_success(self):
        with self.assertRaises(RuntimeError):
            verify_bootsel_transfer('Loaded UF2 image with 10 pages\nNo rp2040 in BOOTSEL mode was found', 1, 7)
        report = 'Loaded UF2 image with 10 pages\nFound rp2040 device on USB bus 1 address 7\nFlashing...\nRebooting device'
        verify_bootsel_transfer(report, 1, 7)
        with self.assertRaises(RuntimeError):
            verify_bootsel_transfer(report, 1, 8)
    def test_bootsel_command_contains_selected_bus_and_address(self):
        with TemporaryDirectory() as root:
            root = Path(root)
            port = root / "sysfs/1-1.2"
            port.mkdir(parents=True)
            for key, value in {"idVendor": "2e8a", "idProduct": "0003", "busnum": "1", "devnum": "7"}.items():
                (port / key).write_text(value)
            tool = root / "lib/rp2040_flash/rp2040_flash"
            tool.parent.mkdir(parents=True)
            tool.touch()
            image = root / "out/katapult.withclear.uf2"
            image.parent.mkdir()
            image.touch()
            command = bootsel_target_command(root, "out/katapult.withclear.uf2", "1-1.2", "dfu_001_007_2e8a_0003", root / "sysfs")
            self.assertEqual(command[-2:], ["1", "7"])
            (port / "devnum").write_text("8")
            with self.assertRaises(ValueError):
                bootsel_target_command(root, "out/katapult.withclear.uf2", "1-1.2", "dfu_001_007_2e8a_0003", root / "sysfs")

    def test_uf2_cannot_target_bootloader_region_for_an_application(self):
        data = bytearray(512)
        struct.pack_into("<8I", data, 0, 0x0A324655, 0x9E5D5157, 0x2000, 0x10004000, 256, 0, 1, 0xE48BFF56)
        struct.pack_into("<I", data, 508, 0x0AB16F30)
        with TemporaryDirectory() as root:
            image = Path(root) / "image.uf2"
            image.write_bytes(data)
            verify_rp2040_uf2(image, 0x10004000)
            struct.pack_into("<I", data, 12, 0x10000000)
            image.write_bytes(data)
            with self.assertRaises(ValueError):
                verify_rp2040_uf2(image, 0x10004000)

    def test_can_loader_and_stored_elf_must_agree(self):
        payload = b"firmware"
        data = bytearray(256 + len(payload))
        data[:7] = b"\x7fELF\x01\x01\x01"
        struct.pack_into("<H", data, 18, 40)
        struct.pack_into("<I", data, 28, 52)
        struct.pack_into("<HH", data, 42, 32, 1)
        struct.pack_into("<8I", data, 52, 1, 256, 0x08002000, 0x08002000, len(payload), len(payload), 5, 4)
        data[256:] = payload
        with TemporaryDirectory() as root:
            elf, binary = Path(root) / "image.elf", Path(root) / "image.bin"
            elf.write_bytes(data)
            binary.write_bytes(payload)
            manifest = {"build": {"settings": {"architecture": "stm32", "processor": "STM32G0B1", "bootloader_offset": "8KiB"}},
                        "artifact": {"elf_path": str(elf), "elf_sha256": hashlib.sha256(data).hexdigest(), "path": str(binary)}}
            report = "Katapult Connected\nMCU type: stm32g0b1xx\nApplication Start: 0x8002000\nStatus Request Complete"
            verify_can_image_address(report, manifest)
            with self.assertRaises(ValueError):
                verify_can_image_address(report.replace("stm32g0b1xx", "stm32h723xx"), manifest)
            with self.assertRaises(ValueError):
                verify_can_image_address(report.replace("8002000", "8008000"), manifest)
            elf.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify_can_image_address(report, manifest)

    def test_cartographer_unknown_revision_and_missing_flavour_are_not_guessed(self):
        self.assertIsNone(cartographer_probe_version({"name": "cartographer", "transport": "usb", "detected_chip": "stm32g431xx"}))
        with self.assertRaises(ValueError):
            select_vendor_firmware({"available_versions": [{"version": "6.2.0", "firmware": {"lite": {"path": "lite.bin"}}}]}, "6.2.0", "full")
