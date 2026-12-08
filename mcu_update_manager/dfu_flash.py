from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import urlopen
import json
import re
import sys
import struct
import subprocess
import time
from uuid import uuid4

from .firmware_source import inspect_firmware_sources
from .dfu_target import select_dfu_port
from .io_utils import atomic_write_json
from .prepare_build import generate_klipper_dot_config, sanitize_path_part
from .profiles import HardwareProfile, automatic_build_ready, load_profiles
from .custom_profiles import is_custom_profile
from .flash_plan import katapult_status_command


def profile_catalog(profile_paths: list[str | Path], custom_profile_dir: str | Path | None = None, *, can_bitrate: str | None = None) -> list[dict[str, Any]]:
    profiles = load_profiles(profile_paths)
    items = []
    for profile in profiles:
        initial = profile.initial_flash
        build_ready = automatic_build_ready(profile.build)
        bootloader_ready = automatic_build_ready(profile.bootloader)
        items.append(
            {
                "id": profile.id,
                "name": profile.name,
                "vendor": profile.vendor,
                "family": profile.family,
                "path": profile.path,
                "custom": bool(custom_profile_dir and is_custom_profile(profile, custom_profile_dir)),
                "chips": profile.match.get("chips", []),
                "transports": profile.match.get("transports", []),
                "supports_dfu": initial.get("method") in {"dfu_util", "klipper_make_flash_dfu", "rp2040_bootsel_make_flash"},
                "supports_katapult": bootloader_ready,
                "supports_klipper": build_ready,
                "verification": {
                    "ready": build_ready and (not profile.bootloader or bootloader_ready),
                    "reasons": profile_verification_reasons(profile),
                },
                "settings": {
                    "klipper": profile_settings(profile.build, can_bitrate=can_bitrate),
                    "katapult": profile_settings(profile.bootloader, can_bitrate=can_bitrate),
                    "initial_flash_method": initial.get("method"),
                    "update_method": profile.flash.get("method") or profile.update.get("method"),
                    "sources": profile.source,
                },
                "custom_template": profile.build.get("firmware") == "klipper" and bool(profile.build.get("architecture") and profile.build.get("processor")),
                "initial_flash": {
                    "method": initial.get("method"),
                    "dfu_vid_pid": initial.get("dfu_vid_pid"),
                    "boot_vid_pid": initial.get("boot_vid_pid"),
                    "physical_steps": initial.get("physical_steps") if isinstance(initial.get("physical_steps"), list) else [],
                    "after_katapult_steps": initial.get("after_katapult_steps") if isinstance(initial.get("after_katapult_steps"), list) else [],
                },
                "targets": catalog_firmware_targets(profile, can_bitrate),
            }
        )

    return sorted(items, key=lambda item: (str(item["family"]), str(item["name"])))


def catalog_firmware_targets(profile: HardwareProfile, can_bitrate: str | None) -> list[dict[str, Any]]:
    targets = []
    for target in firmware_targets(profile):
        try:
            config = target_build_config(profile, target["kind"], target["communication"], str(can_bitrate or "Unknown"))
        except ValueError:
            continue
        targets.append({**target, "settings": profile_settings(config, can_bitrate=can_bitrate)})
    return targets


def profile_settings(config: dict[str, Any], *, can_bitrate: str | None = None) -> dict[str, Any]:
    fields = (
        "architecture", "processor", "clock_reference", "bootloader_offset",
        "application_start_offset", "communication", "can_rx_pin", "can_tx_pin",
        "can_rx_gpio", "can_tx_gpio", "usb_pins", "can_bitrate",
        "gpio_pins_on_startup", "status_led_pin", "support_double_click_reset",
    )
    settings = {key: config[key] for key in fields if config.get(key) is not None}
    if str(settings.get("can_bitrate", "")).strip() == "{{ can_bitrate }}":
        value = str(can_bitrate or "").strip()
        settings["can_bitrate"] = value if value.isdigit() and int(value) > 0 else "Unknown"
    return settings


def profile_verification_reasons(profile: HardwareProfile) -> list[str]:
    reasons = []
    configs = (("Klipper/Kalico", profile.build), ("Katapult", profile.bootloader))
    for label, config in configs:
        if not config:
            continue
        if config.get("requires_esoterical_image_extraction"):
            reasons.append(f"{label}: menuconfig values have not been extracted from the source images")
        if config.get("requires_manual_menuconfig"):
            reasons.append(f"{label}: manual menuconfig verification is required")
        if config.get("requires_exact_profile"):
            reasons.append(f"{label}: exact board revision must be selected")
        if config.get("import_config"):
            reasons.append(f"{label}: a verified configuration must be imported")
        if not automatic_build_ready(config) and not any(config.get(key) for key in (
            "requires_esoterical_image_extraction", "requires_manual_menuconfig",
            "requires_exact_profile", "import_config",
        )):
            reasons.append(f"{label}: required build settings are incomplete")
    if not profile.build:
        reasons.append("Klipper/Kalico: build settings are not documented")
    return reasons


def firmware_targets(profile: HardwareProfile) -> list[dict[str, str]]:
    if profile.initial_flash.get("method") not in {"dfu_util", "klipper_make_flash_dfu", "rp2040_bootsel_make_flash"}:
        return []
    targets: list[dict[str, str]] = []
    if automatic_build_ready(profile.bootloader):
        boot_comm = str(profile.bootloader.get("communication") or "usb")
        targets.append({"kind": "katapult", "communication": boot_comm, "label": f"Katapult ({boot_comm})"})
        if (boot_comm != "canbus" and profile.build.get("communication") != "usb_to_canbus_bridge"
                and profile.bootloader.get("can_rx_pin") and profile.bootloader.get("can_tx_pin")):
            targets.append({"kind": "katapult", "communication": "canbus", "label": "Katapult (CAN)"})

    if automatic_build_ready(profile.build) and not automatic_build_ready(profile.bootloader):
        build_comm = str(profile.build.get("communication") or "usb")
        targets.append({"kind": "klipper", "communication": build_comm, "label": f"Klipper ({build_comm})"})
        if profile.family == "mainboard" and profile.build.get("can_rx_pin") and profile.build.get("can_tx_pin"):
            targets.append({"kind": "klipper", "communication": "usb_to_canbus_bridge", "label": "Klipper USB-CAN bridge"})

    seen = set()
    unique = []
    for target in targets:
        key = (target["kind"], target["communication"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(target)
    return unique


def dfu_flash(
    *,
    profile_id: str,
    firmware_kind: str,
    communication: str,
    profile_paths: list[str | Path],
    klipper_path: str | None,
    kalico_path: str | None,
    katapult_path: str | None,
    build_root: str | Path = "builds",
    firmware_ref: str = "current",
    can_bitrate: str = "1000000",
    execute: bool = False,
    dfu_device_id: str | None = None,
    usb_bootloader: str | None = None,
    moonraker_url: str = "http://127.0.0.1:7125",
) -> dict[str, Any]:
    profiles = {profile.id: profile for profile in load_profiles(profile_paths)}
    if profile_id not in profiles:
        raise ValueError(f"Profile not found: {profile_id}")

    profile = profiles[profile_id]
    if profile.initial_flash.get("method") not in {"dfu_util", "klipper_make_flash_dfu", "rp2040_bootsel_make_flash"}:
        raise ValueError(f"Profile does not support automatic initial flashing: {profile_id}")
    if usb_bootloader:
        if (firmware_kind != "klipper" or not automatic_build_ready(profile.bootloader)
                or profile.bootloader.get("communication") != "usb"
                or profile.build.get("architecture") != "stm32"
                or communication != profile.build.get("communication")
                or not re.fullmatch(r"usb-[Kk]atapult_[A-Za-z0-9_-]+", usb_bootloader)):
            raise ValueError("Unsupported USB Katapult continuation for this profile or device.")
    elif not any(target["kind"] == firmware_kind and target["communication"] == communication for target in firmware_targets(profile)):
        raise ValueError(f"Firmware target is not supported by this profile: {firmware_kind} ({communication})")
    build_config = target_build_config(profile, firmware_kind, communication, can_bitrate)
    source = source_for_target(firmware_kind, klipper_path, kalico_path, katapult_path)
    from .path_safety import device_directory, contained_path
    device_dir = device_directory(build_root, sanitize_path_part(dfu_device_id or "dfu"))
    build_dir = contained_path(device_dir, device_dir / "dfu" / sanitize_path_part(profile_id) / firmware_kind / sanitize_path_part(communication))
    if execute:
        build_dir = contained_path(device_dir, build_dir / "jobs" / uuid4().hex)
    config_path = build_dir / ".config.mcu-update-manager"
    log_path = build_dir / "dfu-flash.log"
    result_path = build_dir / "dfu-flash-result.json"
    artifact = artifact_path(source["path"], firmware_kind)
    commands = command_plan(source["path"], config_path, profile, firmware_kind, communication, artifact)
    if usb_bootloader:
        serial = Path("/dev/serial/by-id") / usb_bootloader
        tool = [sys.executable, str(Path(katapult_path or "~/katapult").expanduser() / "scripts/flashtool.py"), "-d", str(serial)]
        commands[-1] = [*tool, "-f", str(artifact)]

    result: dict[str, Any] = {
        "action": "dfu_flash",
        "execute": execute,
        "status": "planned",
        "profile": {
            "id": profile.id,
            "name": profile.name,
            "family": profile.family,
            "vendor": profile.vendor,
        },
        "target": {
            "firmware_kind": firmware_kind,
            "communication": communication,
            "firmware_ref": firmware_ref,
        },
        "source": source,
        "workspace": {
            "build_dir": str(build_dir),
            "config": str(config_path),
            "log": str(log_path),
            "metadata": str(result_path),
        },
        "artifact": str(artifact),
        "commands_preview": printable_commands(commands),
        "initial_flash": profile.initial_flash,
    }

    if not execute:
        return result

    result["dfu_device_id"] = dfu_device_id

    build_dir.mkdir(parents=True, exist_ok=True)
    config_path.write_text(config_for_target(firmware_kind, build_config), encoding="utf-8")
    reset_log(log_path, result)
    result["status"] = "running"
    result["started_at"] = now_iso()
    result["current_step"] = None
    result["steps"] = [
        {"id": step_id, "label": step_label, "status": "pending"}
        for step_id, step_label in dfu_step_descriptions(firmware_kind, communication)
    ]
    atomic_write_json(result_path, result)
    existing_usb_serials = usb_firmware_serials(build_config)
    if usb_bootloader:
        result["steps"][3]["label"] = "Verify USB Katapult and flash application"

    try:
        from .build_firmware import prepare_selected_source
        source_root = Path(source["path"])
        isolated_source = build_dir / f"source-{uuid4().hex}"
        prepare_selected_source(source_root, "current" if firmware_kind == "katapult" else firmware_ref,
                                isolated_source, log_path)
        source = {**source, "path": str(isolated_source)}
        artifact = artifact_path(source["path"], firmware_kind)
        commands = command_plan(source["path"], config_path, profile, firmware_kind, communication, artifact)
        if usb_bootloader:
            commands[-1] = [*tool, "-f", str(artifact)]
        result["build_source"] = str(isolated_source)
        result["artifact"] = str(artifact)
        result["commands_preview"] = printable_commands(commands)
        atomic_write_json(result_path, result)
        for index, command in enumerate(commands):
            if index == 3:
                from .kconfig_validation import require_assignments
                requested = config_for_target(firmware_kind, build_config)
                require_assignments(requested, config_path.read_text())
                if build_config.get("architecture") == "stm32":
                    expected = stm32_image_address(profile, firmware_kind)
                    verify_stm32_image(artifact.with_suffix(".elf"), artifact, expected)
                    result["verified_image_address"] = hex(expected)
                    atomic_write_json(result_path, result)
                require_idle_printer(moonraker_url)
                if usb_bootloader:
                    if not serial.is_symlink() or not serial.exists():
                        raise RuntimeError("The selected USB Katapult is no longer connected.")
                    verify_katapult_status(run_logged(katapult_status_command(command), log_path), build_config)
                    requested = {line for line in config_for_target("klipper", build_config).splitlines() if line.startswith("CONFIG_")}
                    if not requested.issubset(set(config_path.read_text().splitlines())):
                        raise RuntimeError("Resolved firmware settings differ from the selected profile.")
                    require_idle_printer(moonraker_url)
                elif "dfu-util" in command:
                    vid_pid = str(profile.initial_flash.get("dfu_vid_pid") or "0483:df11")
                    command = [*command, "-p", select_dfu_port(dfu_device_id, vid_pid)]
                    result["commands_preview"][index] = " ".join(command)
                elif profile.initial_flash.get("method") == "rp2040_bootsel_make_flash":
                    if not dfu_device_id:
                        raise RuntimeError("Select the RP2040 BOOTSEL device after scanning before flashing.")
                    vid_pid = str(profile.initial_flash.get("boot_vid_pid") or "2e8a:0003")
                    image = "out/katapult.withclear.uf2" if firmware_kind == "katapult" else "out/klipper.uf2"
                    # Build tools and an address-carrying UF2; never invoke family-wide make flash.
                    run_logged(["make", "-C", source["path"], "lib/rp2040_flash/rp2040_flash",
                                "out/katapult.uf2" if firmware_kind == "katapult" else image,
                                f"KCONFIG_CONFIG={config_path}"], log_path)
                    offset = 0 if firmware_kind == "katapult" else {"No bootloader": 0, "16KiB": 16384}[build_config["bootloader_offset"]]
                    verify_rp2040_uf2(Path(source["path"]) / image, 0x10000000 + offset)
                    port = select_dfu_port(dfu_device_id, vid_pid)
                    command = bootsel_target_command(Path(source["path"]), image, port, dfu_device_id)
                    require_idle_printer(moonraker_url)
                    result["commands_preview"][index] = " ".join(command)
            step = result["steps"][index]
            step["status"] = "running"
            step["started_at"] = now_iso()
            result["current_step"] = step["id"]
            atomic_write_json(result_path, result)
            try:
                output = run_logged(command, log_path)
                if index == 1:
                    from .kconfig_validation import require_assignments
                    require_assignments(config_for_target(firmware_kind, build_config), config_path.read_text())
                if usb_bootloader and index == 3 and not ("Verification Complete" in output and "Programming Complete" in output):
                    raise RuntimeError("Katapult did not confirm programming and verification. Check the log before retrying.")
                if index == 3 and profile.initial_flash.get("method") == "rp2040_bootsel_make_flash":
                    verify_bootsel_transfer(output, int(command[-2]), int(command[-1]))
            except DfuLeaveUnverified:
                if firmware_kind != "katapult" or communication != "usb" or "-p" not in command:
                    raise RuntimeError("The download completed, but the DFU restart could not be verified. Check the device before continuing.")
                port = command[command.index("-p") + 1]
                wait_for_usb_katapult_port(port, log_path)
            step["status"] = "done"
            step["completed_at"] = now_iso()
            atomic_write_json(result_path, result)
        if firmware_kind == "klipper" and communication == "usb":
            step = result["steps"][len(commands)]
            step["status"] = "running"
            step["started_at"] = now_iso()
            result["current_step"] = step["id"]
            atomic_write_json(result_path, result)
            detected_serial = wait_for_new_usb_firmware_serial(build_config, existing_usb_serials, log_path)
            result["detected_serial"] = detected_serial
            mcu_name = str(build_config.get("mcu_name") or sanitize_path_part(profile.id))
            result["printer_cfg_snippet"] = f"[mcu {mcu_name}]\nserial: {detected_serial}"
            with log_path.open("a", encoding="utf-8") as log:
                log.write("\nAdd this MCU connection to printer.cfg:\n")
                log.write(result["printer_cfg_snippet"] + "\n")
            step["status"] = "done"
            step["completed_at"] = now_iso()
            atomic_write_json(result_path, result)
        result["status"] = "ok"
    except Exception as exc:
        result["status"] = "failed"
        result["error"] = str(exc)
        if result.get("current_step"):
            for step in result["steps"]:
                if step["id"] == result["current_step"]:
                    step["status"] = "failed"
                    step["completed_at"] = now_iso()
                    break
    finally:
        result["current_step"] = None
        result["completed_at"] = now_iso()
        atomic_write_json(result_path, result)

    return result


def verify_katapult_status(output: str, build: dict[str, Any]) -> None:
    chip = re.search(r"^MCU type:\s*(\w+)", output, re.M | re.I)
    address = re.search(r"^Application Start:\s*(0x[0-9a-f]+)", output, re.M | re.I)
    offset = re.fullmatch(r"(8|16|32|64|128)KiB", str(build.get("bootloader_offset")))
    cpu = str(build.get("processor", "")).lower()
    if ("Katapult Connected" not in output or "Status Request Complete" not in output or not cpu
            or not chip or chip[1].lower() not in {cpu, cpu + "xx"} or not address or not offset
            or int(address[1], 16) != 0x08000000 + 1024 * int(offset[1])):
        raise ValueError("USB Katapult processor or application address does not match the confirmed profile.")


def require_idle_printer(moonraker_url: str) -> None:
    url = moonraker_url.rstrip("/") + "/printer/objects/query?print_stats&idle_timeout"
    try:
        with urlopen(url, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
        status = payload.get("result", {}).get("status", {})
        print_state = str(status.get("print_stats", {}).get("state") or "").lower()
        idle_state = str(status.get("idle_timeout", {}).get("state") or "").lower()
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        raise RuntimeError("Could not verify printer state immediately before DFU flash.") from exc
    if print_state in {"printing", "paused"} or idle_state == "printing":
        raise RuntimeError("DFU flash blocked because the printer is printing or paused.")
    if not print_state and idle_state not in {"ready", "idle"}:
        raise RuntimeError("Could not verify idle printer state immediately before DFU flash.")


def target_build_config(profile: HardwareProfile, firmware_kind: str, communication: str, can_bitrate: str) -> dict[str, Any]:
    if firmware_kind == "katapult":
        if not automatic_build_ready(profile.bootloader):
            raise ValueError(f"Profile has no Katapult bootloader config: {profile.id}")
        config = dict(profile.bootloader)
    elif firmware_kind == "klipper":
        if not automatic_build_ready(profile.build):
            raise ValueError(f"Profile has no Klipper build config: {profile.id}")
        config = dict(profile.build)
    else:
        raise ValueError(f"Unsupported firmware_kind: {firmware_kind}")

    config["communication"] = communication
    config["can_bitrate"] = can_bitrate
    if communication in {"canbus", "usb_to_canbus_bridge"}:
        has_stm32_can = config.get("can_rx_pin") and config.get("can_tx_pin")
        has_rp2040_can = config.get("can_rx_gpio") and config.get("can_tx_gpio")
        if not has_stm32_can and not has_rp2040_can:
            raise ValueError(f"Profile does not define CAN pins for {communication}: {profile.id}")

    return config


def source_for_target(
    firmware_kind: str,
    klipper_path: str | None,
    kalico_path: str | None,
    katapult_path: str | None,
) -> dict[str, str]:
    if firmware_kind == "katapult":
        path = Path(katapult_path or "~/katapult").expanduser()
        return {"project": "katapult", "path": str(path)}

    sources = inspect_firmware_sources(klipper_path=klipper_path, kalico_path=kalico_path)
    for source in sources.get("sources", []):
        if source.get("available"):
            return {"project": str(source.get("project")), "path": str(source.get("path"))}
    raise ValueError("No Klipper/Kalico source repository is available.")


def config_for_target(firmware_kind: str, build: dict[str, Any]) -> str:
    if firmware_kind == "klipper":
        return generate_klipper_dot_config(build)
    return generate_katapult_dot_config(build)


def generate_katapult_dot_config(build: dict[str, Any]) -> str:
    if build.get("communication") not in {"usb", "canbus"}:
        raise ValueError("Katapult requires USB or CAN, not a Klipper bridge configuration.")
    for key in ('support_bootloader_entry', 'support_double_click_reset'):
        if key in build and not isinstance(build[key], bool):
            raise ValueError(f'Katapult {key} must be a boolean.')
    led = build.get('status_led_pin') or None
    if led is not None and (not isinstance(led, str) or not re.fullmatch(r'!?(?:P[A-K](?:[0-9]|1[0-5])|gpio(?:[0-9]|[12][0-9]))', led)):
        raise ValueError('Katapult LED must be a literal MCU pin.')
    klipper_like = generate_klipper_dot_config({**build, "bootloader_offset": "No bootloader"})
    lines = [
        "# Auto-generated by mcu-update-manager",
        "# Katapult firmware config.",
    ]
    lines.extend(line for line in klipper_like.splitlines() if line and not line.startswith("#")
                 and not line.startswith("CONFIG_CAN_UUID_USE_CHIPID="))
    app_offsets = {
        "8KiB": "CONFIG_STM32_APP_START_2000=y",
        "16KiB": "CONFIG_STM32_APP_START_4000=y",
        "32KiB": "CONFIG_STM32_APP_START_8000=y",
        "128KiB": "CONFIG_STM32_APP_START_20000=y",
    }
    app_offset = build.get("application_start_offset")
    if build.get("architecture") == "stm32" and app_offset in app_offsets:
        lines.append(app_offsets[app_offset])
    if build.get("architecture") == "stm32" and app_offset not in app_offsets:
        raise ValueError(f"Unsupported Katapult application offset: {app_offset}")
    if build.get("architecture") == "rp2040" and app_offset != "16KiB":
        raise ValueError('Katapult RP2040 requires the explicit 16KiB application offset.')
    if build.get("support_double_click_reset"):
        lines.append("CONFIG_ENABLE_DOUBLE_RESET=y")
    else:
        lines.append("CONFIG_ENABLE_DOUBLE_RESET=n")
    if build.get("status_led") or build.get("status_led_pin"):
        lines.append("CONFIG_ENABLE_LED=y")
    else:
        lines.append("CONFIG_ENABLE_LED=n")
    if build.get("status_led_pin"):
        lines.append(f"CONFIG_STATUS_LED_PIN=\"{build.get('status_led_pin')}\"")
    return "\n".join(lines) + "\n"


def artifact_path(source_path: str, firmware_kind: str) -> Path:
    root = Path(source_path).expanduser()
    if firmware_kind == "katapult":
        return root / "out" / "katapult.bin"
    return root / "out" / "klipper.bin"


def command_plan(
    source_path: str,
    config_path: Path,
    profile: HardwareProfile,
    firmware_kind: str,
    communication: str,
    artifact: Path,
) -> list[list[str]]:
    source = str(Path(source_path).expanduser())
    commands = [
        ["make", "-C", source, "clean", f"KCONFIG_CONFIG={config_path}"],
        ["make", "-C", source, "olddefconfig", f"KCONFIG_CONFIG={config_path}"],
        ["make", "-C", source, f"KCONFIG_CONFIG={config_path}"],
    ]

    initial = profile.initial_flash
    method = str(initial.get("method") or "")
    if method in {"dfu_util", "klipper_make_flash_dfu"} or initial.get("dfu_vid_pid"):
        address = stm32_image_address(profile, firmware_kind)
        destination = f"{hex(address)}:leave"
        if firmware_kind == "katapult":
            destination = f"{hex(address)}:mass-erase:force:leave"
        commands.append(
            [
                "dfu-util", "-R", "-a", "0",
                "-s", destination,
                "-D", str(artifact),
                "-d", str(initial.get("dfu_vid_pid") or "0483:df11"),
            ]
        )
    elif method == "rp2040_bootsel_make_flash" or initial.get("boot_vid_pid"):
        commands.append(["make", "-C", source, "flash", f"FLASH_DEVICE={initial.get('boot_vid_pid', '2e8a:0003')}", f"KCONFIG_CONFIG={config_path}"])
    else:
        raise ValueError(f"Unsupported initial flash method for {profile.id}: {method}")

    return commands


def stm32_image_address(profile: HardwareProfile, firmware_kind: str) -> int:
    config = profile.bootloader if firmware_kind == "katapult" else profile.build
    if config.get("architecture") != "stm32":
        raise ValueError("STM32 DFU requires an explicit STM32 profile.")
    if firmware_kind == "katapult":
        return 0x08000000
    if firmware_kind != "klipper":
        raise ValueError("Unknown STM32 firmware kind.")
    offsets = {"No bootloader": 0, "8KiB": 8192, "16KiB": 16384,
               "32KiB": 32768, "64KiB": 65536, "128KiB": 131072}
    offset = config.get("bootloader_offset")
    if offset not in offsets:
        raise ValueError("Application DFU requires an explicit supported bootloader offset.")
    return 0x08000000 + offsets[offset]


def bootsel_target_command(source: Path, image: str, port: str, device_id: str,
                           sysfs: Path = Path("/sys/bus/usb/devices")) -> list[str]:
    from .dfu_target import DFU_ID
    identity = DFU_ID.fullmatch(device_id or "")
    if not identity or (identity[3].lower(), identity[4].lower()) != ("2e8a", "0003"):
        raise ValueError("Select an exact RP2040 BOOTSEL device.")
    target = sysfs / port
    bus = int((target / "busnum").read_text().strip())
    address = int((target / "devnum").read_text().strip())
    if ((bus, address) != (int(identity[1]), int(identity[2]))
            or (target / "idVendor").read_text().strip().lower() != "2e8a"
            or (target / "idProduct").read_text().strip().lower() != "0003"):
        raise ValueError("BOOTSEL identity changed after discovery.")
    tool, firmware = source / "lib/rp2040_flash/rp2040_flash", source / image
    if not tool.is_file() or not firmware.is_file():
        raise ValueError("The exact RP2040 flash tool or UF2 image is missing.")
    return [str(tool), str(firmware), str(bus), str(address)]


def verify_rp2040_uf2(path: Path, expected: int) -> None:
    data = path.read_bytes()
    if not data or len(data) % 512:
        raise ValueError("Invalid RP2040 UF2 size.")
    addresses = []
    block_numbers = set()
    total = len(data) // 512
    for offset in range(0, len(data), 512):
        magic1, magic2, flags, address, size, number, count, family = struct.unpack_from("<8I", data, offset)
        if ((magic1, magic2) != (0x0A324655, 0x9E5D5157)
                or struct.unpack_from("<I", data, offset + 508)[0] != 0x0AB16F30
                or not flags & 0x2000 or flags & 1 or family != 0xE48BFF56
                or count != total or not 0 <= number < total or number in block_numbers
                or size != 256 or address % 256 or address < expected or address + size > 0x10200000):
            raise ValueError("UF2 block targets the wrong processor or flash region.")
        block_numbers.add(number)
        addresses.append((address, address + size))
    addresses.sort()
    if addresses[0][0] != expected or any(left[1] > right[0] for left, right in zip(addresses, addresses[1:])):
        raise ValueError("UF2 has an incorrect base address or overlapping block addresses.")


def verify_bootsel_transfer(output: str, bus: int, address: int) -> None:
    # rp2040_flash can exit zero when no device was found; require transfer evidence.
    found = re.search(r'Found rp2040 device on USB bus (\d+) address (\d+)', output)
    pages = re.search(r'Loaded UF2 image with (\d+) pages', output)
    if (not found or tuple(map(int, found.groups())) != (bus, address)
            or not pages or int(pages[1]) <= 0 or 'Flashing' not in output or 'Rebooting device' not in output):
        raise RuntimeError('BOOTSEL flasher did not confirm a transfer to the selected USB bus/address.')


def verify_stm32_image(elf_path: Path, binary_path: Path, expected: int, flash_end: int = 0x08200000) -> None:
    """Check ARM ELF load addresses and bind the actual .bin bytes before writing."""
    elf = elf_path.read_bytes()
    binary = binary_path.read_bytes()
    if len(elf) < 52 or elf[:7] != b"\x7fELF\x01\x01\x01" or struct.unpack_from("<H", elf, 18)[0] != 40:
        raise ValueError("Expected a 32-bit little-endian ARM ELF image.")
    phoff = struct.unpack_from("<I", elf, 28)[0]
    entry_size, count = struct.unpack_from("<HH", elf, 42)
    if entry_size != 32 or not 1 <= count <= 128 or phoff < 52 or phoff + count * entry_size > len(elf):
        raise ValueError("Invalid ELF program-header table.")
    segments = []
    for index in range(count):
        kind, offset, _, physical, size, _, _, _ = struct.unpack_from("<8I", elf, phoff + index * entry_size)
        if kind != 1 or not size:
            continue
        if offset + size > len(elf) or physical < expected or physical + size > flash_end:
            raise ValueError("ELF load segment is outside the expected application flash region.")
        start = physical - expected
        if start + size > len(binary) or binary[start:start + size] != elf[offset:offset + size]:
            raise ValueError("Binary does not match the ELF load segments.")
        segments.append((physical, physical + size))
    if not segments or min(start for start, _ in segments) != expected or max(end for _, end in segments) - expected != len(binary):
        raise ValueError("Firmware link address or binary extent does not match the selected DFU target.")


def printable_commands(commands: list[list[str]]) -> list[str]:
    return [" ".join(command) for command in commands]


def dfu_step_descriptions(firmware_kind: str, communication: str) -> list[tuple[str, str]]:
    firmware_name = "Katapult" if firmware_kind == "katapult" else "Klipper/Kalico"
    steps = [
        ("clean", "Clean previous build"),
        ("config", f"Resolve {firmware_name} configuration"),
        ("compile", f"Compile {firmware_name} firmware"),
        ("flash_dfu", "Flash firmware through STM32 DFU"),
    ]
    if firmware_kind == "klipper" and communication == "usb":
        steps.append(("verify_usb", "Verify USB MCU returned"))
    return steps


def run_logged(command: list[str], log_path: Path) -> str:
    with log_path.open("a", encoding="utf-8") as log:
        log.write(f"\n$ {' '.join(command)}\n")
        result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=300)
        output = result.stdout + result.stderr
        log.write(output)

    if result.returncode != 0:
        if direct_dfu_leave_error(command, output):
            raise DfuLeaveUnverified("DFU download completed; verify the bootloader before continuing.")
        if benign_stm32_leave_error(command, output):
            with log_path.open("a", encoding="utf-8") as log:
                log.write("\n# STM32 disconnected during DFU leave after a successful download; verifying USB re-enumeration.\n")
            return output
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(command)}")
    return output


class DfuLeaveUnverified(RuntimeError):
    pass


def direct_dfu_leave_error(command: list[str], output: str) -> bool:
    markers = ("File downloaded successfully", "Submitting leave request", "Error during download get_status")
    positions = [output.find(marker) for marker in markers]
    return (any(Path(part).name == "dfu-util" for part in command) and "-R" in command
            and all(pos >= 0 for pos in positions) and positions == sorted(positions))


def wait_for_usb_katapult_port(port: str, log_path: Path, timeout: int = 15) -> None:
    device = Path("/sys/bus/usb/devices") / port
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            vendor = (device / "idVendor").read_text().strip().lower()
            product = (device / "idProduct").read_text().strip().lower()
            if (vendor, product) == ("1d50", "6177"):
                with log_path.open("a", encoding="utf-8") as log:
                    log.write("\n# Katapult USB device detected on the selected DFU port. Verify its status before flashing Klipper.\n")
                return
        except OSError:
            pass
        time.sleep(1)
    raise RuntimeError("DFU download completed, but USB Katapult was not detected on the selected port. Remove the BOOT jumper, reconnect the board and verify Katapult before continuing.")


def benign_stm32_leave_error(command: list[str], output: str) -> bool:
    return (
        "flash" in command
        and any("FLASH_DEVICE=0483:df11" in part for part in command)
        and "File downloaded successfully" in output
        and "Submitting leave request" in output
        and "Error during download get_status" in output
    )


def usb_firmware_serials(build: dict[str, Any]) -> set[str]:
    serial_dir = Path("/dev/serial/by-id")
    if not serial_dir.exists():
        return set()
    processor = str(build.get("processor") or "").lower()
    return {
        str(path)
        for path in serial_dir.iterdir()
        if processor in path.name.lower() and ("usb-klipper_" in path.name.lower() or "usb-kalico_" in path.name.lower())
    }


def wait_for_new_usb_firmware_serial(
    build: dict[str, Any],
    existing: set[str],
    log_path: Path,
    timeout: int = 45,
) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        matches = usb_firmware_serials(build)
        new_matches = sorted(matches - existing)
        if new_matches:
            serial = new_matches[0]
            with log_path.open("a", encoding="utf-8") as log:
                log.write(f"Detected flashed USB MCU: {serial}\n")
            return serial
        time.sleep(1)
    raise RuntimeError("Firmware download completed, but the flashed USB MCU did not appear in /dev/serial/by-id.")


def reset_log(log_path: Path, result: dict[str, Any]) -> None:
    log_path.write_text("# mcu-update-manager DFU flash log\n" + json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
