"""Target-bound Cartographer USB update helper. No first-match device selection."""
import argparse
from pathlib import Path
import re
import subprocess
import time


def usb_port(serial):
    tty = Path(serial).resolve(strict=True).name
    device = (Path("/sys/class/tty") / tty / "device").resolve(strict=True)
    for parent in (device, *device.parents):
        if (parent / "idVendor").is_file() and (parent / "idProduct").is_file():
            return parent
    raise ValueError("Cannot establish the selected device's physical USB port.")


def select_on_port(serials, port, locate=usb_port):
    matches = []
    for serial in serials:
        try:
            if locate(serial) == port:
                matches.append(str(serial))
        except (OSError, ValueError):
            continue
    if len(matches) > 1:
        raise ValueError("Multiple Katapult devices matched the selected port.")
    return matches[0] if matches else None


def verify_status(output, chip, firmware):
    model = re.search(r"^MCU type:\s*(\w+)\s*$", output, re.M | re.I)
    address = re.search(r"^Application Start:\s*(0x[0-9a-f]+)\s*$", output, re.M | re.I)
    offset = re.search(r"_(\d+)kib_offset\.bin$", Path(firmware).name, re.I)
    normalize = lambda value: value.lower().removesuffix("xx")
    if not chip or not model or normalize(model[1]) != normalize(chip):
        raise ValueError("Katapult processor does not match the selected probe.")
    if ("Katapult Connected" not in output or "Status Request Complete" not in output
            or not address or not offset or int(address[1], 16) != 0x08000000 + 1024 * int(offset[1])):
        raise ValueError("Katapult address does not match the firmware's explicit application offset.")


def run(command, cwd=None, timeout=90):
    print("$ " + repr(command), flush=True)
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    output = result.stdout + "\n" + result.stderr
    print(output, flush=True)
    if result.returncode:
        raise RuntimeError(f"Command failed with exit code {result.returncode}")
    return output


def update(serial, firmware, chip, python, flashtool, klipper):
    port = usb_port(serial)
    run([python, "-c", "import flash_usb; flash_usb.enter_bootloader(" + repr(serial) + ")"],
        cwd=str(Path(klipper) / "scripts"))
    deadline = time.monotonic() + 30
    target = None
    while time.monotonic() < deadline:
        target = select_on_port(Path("/dev/serial/by-id").glob("*katapult*"), port)
        if target:
            break
        time.sleep(1)
    if not target:
        raise RuntimeError("The selected probe did not return as Katapult on its original USB port.")
    tool = [python, flashtool, "-d", target]
    verify_status(run([*tool, "-s"]), chip, firmware)
    if usb_port(target) != port:
        raise ValueError("USB target changed after verification; refusing to write.")
    output = run([*tool, "-f", firmware], timeout=180)
    if "Verification Complete" not in output or "Programming Complete" not in output:
        raise RuntimeError("Katapult did not confirm programming and verification.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("serial", "firmware", "chip", "python", "flashtool", "klipper"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    update(**vars(args))


if __name__ == "__main__":
    main()
