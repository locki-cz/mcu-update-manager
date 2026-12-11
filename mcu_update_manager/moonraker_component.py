from __future__ import annotations

from pathlib import Path
from typing import Any
import asyncio
import json
import re
import subprocess
import sys
import hashlib
from contextvars import ContextVar
from contextlib import suppress
from contextlib import nullcontext
from urllib.parse import quote
from urllib.request import Request, urlopen

from .io_utils import atomic_write_json
from .custom_profiles import get_profile, is_custom_profile, profile_fields, save_custom_profile
from .build_plan import first_available_source
from .devices import devices_by_id, load_devices
from .hardware_options import processor_options
from .operation_cache import finish_operation, is_active, mark_interrupted, new_operation, read_operation, write_operation
from .profiles import automatic_build_ready, load_profiles
from .status import latest_operation_for_device
from .shared_lock import aldis_operation_lock, OperationLockError
from .can_safety import interface_bitrate
from .confirmed_plans import ConfirmedPlans

_write_request = ContextVar("mcu_write_request", default=None)
_operation_lock_owned = ContextVar("mcu_operation_lock_owned", default=False)


def load_component(config: Any) -> "MCUUpdateManagerComponent":
    return MCUUpdateManagerComponent(config)


class MCUUpdateManagerComponent:
    def __init__(self, config: Any) -> None:
        self.server = config.get_server()
        self.enabled = config.getboolean("enabled", True)
        self.repo_path = Path(config.get("repo_path", "~/mcu-update-manager")).expanduser()
        self.printer_cfg = config.get("printer_cfg", "~/printer_data/config/printer.cfg")
        self.serial_dir = config.get("serial_dir", "/dev/serial/by-id")
        self.devices_path = config.get("devices_path", "devices.yaml")
        self.can_interface = config.get("can_interface", "can0")
        self.can_bitrate = config.get("can_bitrate", "1000000")
        self.katapult_path = config.get("katapult_path", "~/katapult")
        self.klipper_path = config.get("klipper_path", "~/klipper")
        self.kalico_path = config.get("kalico_path", "~/kalico")
        self.cartographer_firmware_path = config.get("cartographer_firmware_path", "~/cartographer_firmware")
        self.profile_dirs = config.get("profile_dirs", "profiles")
        self.custom_profile_dir = Path(config.get("custom_profile_dir", "~/printer_data/config/mcu-update-manager/profiles")).expanduser()
        self.build_root = config.get("build_root", "builds")
        self.artifact_root = config.get("artifact_root", "artifacts")
        self.cache_path = self.repo_path / config.get("cache_path", "cache/operation.json")
        self.moonraker_url = config.get("moonraker_url", "http://127.0.0.1:7125")
        self.operation_lock = asyncio.Lock()
        self.active_task: asyncio.Task[None] | None = None
        self.confirmed_plans = ConfirmedPlans()
        from .worker import worker_alive
        if not worker_alive(self.cache_path):
            mark_interrupted(self.cache_path)

        if not self.enabled:
            return

        self.server.register_endpoint("/machine/mcu-update-manager/protocol", ["GET"], self._handle_protocol)
        self.server.register_endpoint("/machine/mcu-update-manager/history", ["GET"], self._handle_history)
        self.server.register_endpoint("/machine/mcu-update-manager/acknowledge_recovery", ["POST"], self._write_handler(self._handle_acknowledge_recovery))

        self.server.register_endpoint(
            "/machine/mcu-update-manager/status",
            ["GET"],
            self._handle_status,
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/operation",
            ["GET"],
            self._handle_operation,
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/log",
            ["GET"],
            self._handle_log,
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/confirm",
            ["POST"],
            self._write_handler(self._handle_confirm),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/profile",
            ["GET"],
            self._handle_get_profile,
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/profile/options",
            ["GET"],
            self._handle_profile_options,
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/profile/save",
            ["POST"],
            self._write_handler(self._handle_save_profile),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/switch_firmware_ref",
            ["POST"],
            self._write_handler(self._handle_switch_firmware_ref),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/compare_firmware_ref",
            ["POST"],
            self._handle_compare_firmware_ref,
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/build",
            ["POST"],
            self._write_handler(self._handle_build),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/update_legacy",
            ["POST"],
            self._write_handler(self._handle_update_legacy),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/flash",
            ["POST"],
            self._write_handler(self._handle_flash),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/cartographer_flash",
            ["POST"],
            self._write_handler(self._handle_cartographer_flash),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/cartographer_usb_to_can",
            ["POST"],
            self._write_handler(self._handle_cartographer_usb_to_can),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/cartographer_dfu_flash",
            ["POST"],
            self._write_handler(self._handle_cartographer_dfu_flash),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/dfu_flash",
            ["POST"],
            self._write_handler(self._handle_dfu_flash),
        )
        self.server.register_endpoint(
            "/machine/mcu-update-manager/verify",
            ["POST"],
            self._write_handler(self._handle_verify),
        )

    async def _handle_protocol(self, _web_request: Any) -> dict[str, Any]:
        from .worker import worker_ready
        return {"api_version": 2, "worker_ready": worker_ready(self.cache_path)}

    async def _handle_history(self, _web_request: Any) -> dict[str, Any]:
        from .history import collect_history, record_aldis
        def collect():
            warning = ''
            try:
                body = json.dumps({'agent': 'aldis', 'method': 'status', 'arguments': None}).encode()
                request = Request(self.moonraker_url.rstrip('/') + '/server/extensions/request',
                                  data=body, headers={'Content-Type': 'application/json'})
                with urlopen(request, timeout=3) as response:
                    record_aldis(self.cache_path, json.load(response).get('result', {}))
            except Exception:
                warning = 'The latest Aldis run could not be collected; recorded history is still available.'
            result = collect_history(self.cache_path)
            result['warning'] = warning
            return result
        return await asyncio.to_thread(collect)

    async def _handle_acknowledge_recovery(self, request):
        operation = read_operation(self.cache_path)
        if (not operation or operation.get("status") != "interrupted"
                or request.get_str("job_id") != operation.get("job_id")
                or not request.get_boolean("device_checked", False)):
            raise self.server.error("Inspect the interrupted device and explicitly acknowledge this job before clearing recovery.")
        operation["interruption_error"] = operation.get("error")
        operation["recovery_acknowledged"] = True
        finish_operation(self.cache_path, operation, status="cancelled")
        return {"status": "cancelled", "message": "Interrupted job cancelled after inspection. It will not be replayed; a new confirmed plan is required."}

    def _write_handler(self, handler):
        async def checked(web_request):
            if web_request.get_int("protocol_version", 0) != 2:
                raise self.server.error("Frontend/backend protocol mismatch. Install matching mcu-update-manager UI and backend before making changes.")
            context = _write_request.set(web_request)
            try:
                return await handler(web_request)
            finally:
                _write_request.reset(context)
        return checked

    async def _handle_status(self, web_request: Any) -> dict[str, Any]:
        refresh = web_request.get_str("refresh_repositories", "false").lower() == "true"
        configured_only = web_request.get_str("configured_only", "false").lower() == "true"
        command = self._status_command()
        if refresh:
            command.append("--refresh-repositories")
        if configured_only:
            command.append("--configured-only")
        status_cache = self.repo_path / "cache" / "last-status.json"
        try:
            result = await self._run_json(command)
        except OperationLockError as exc:
            cached = read_operation(status_cache)
            if not cached:
                raise self.server.error("Discovery is deferred while a firmware operation holds the lock; no cached inventory is available.") from exc
            cached.setdefault("discovery", {})["scan_deferred"] = True
            cached["discovery"]["warning"] = "Firmware operation in progress; showing cached inventory without scanning devices."
            return cached
        if not configured_only or not status_cache.exists():
            atomic_write_json(status_cache, result)
        scan_cache = self.repo_path / "cache" / "last-scan.json"
        if configured_only:
            try:
                result["discovery"]["scanned_at"] = json.loads(scan_cache.read_text(encoding="utf-8")).get("scanned_at")
            except (OSError, ValueError, AttributeError, KeyError):
                pass
        else:
            with suppress(OSError):
                atomic_write_json(scan_cache, {"scanned_at": result.get("discovery", {}).get("scanned_at")})
        return result

    async def _handle_operation(self, _web_request: Any) -> dict[str, Any]:
        cached = read_operation(self.cache_path)
        from .worker import worker_alive
        if is_active(cached) and not worker_alive(self.cache_path):
            cached = mark_interrupted(self.cache_path)
        if not cached:
            return {"status": "idle", "job": None, "operation": None}

        device_id = cached.get("device_id")
        operation = None
        if device_id:
            operation = latest_operation_for_device(
                device_id=str(device_id),
                build_root=str(self.repo_path / self.build_root),
            )
        return {"status": cached.get("status", "unknown"), "job": cached, "operation": operation}

    async def _handle_log(self, web_request: Any) -> dict[str, Any]:
        device_id = web_request.get_str("device_id")
        operation = latest_operation_for_device(
            device_id=device_id,
            build_root=str(self.repo_path / self.build_root),
        )
        if not operation or not operation.get("log"):
            raise self.server.error(f"No operation log is available for device: {device_id}")

        log_path = Path(str(operation["log"])).expanduser().resolve()
        build_root = (self.repo_path / self.build_root).resolve()
        if not log_path.is_relative_to(build_root):
            raise self.server.error("Operation log is outside the configured build directory.")
        try:
            content = log_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise self.server.error(f"Could not read operation log: {exc}") from exc
        return {
            "device_id": device_id,
            "filename": log_path.name,
            "content": content[-2_000_000:],
            "truncated": len(content) > 2_000_000,
        }

    async def _handle_confirm(self, web_request: Any) -> dict[str, Any]:
        device_id = web_request.get_str("device_id")
        profile_id = web_request.get_str("profile_id")
        profile = get_profile(load_profiles(self._profile_paths()), profile_id)
        discovery_path = self.repo_path / "discovery.json"
        discovery = await self._run_json(self._discover_command())
        selected = next((item for item in discovery.get("devices", []) if item.get("id") == device_id), None)
        if selected is None:
            raise self.server.error(f"Device not found in discovery: {device_id}")
        chip = str(selected.get("detected_chip") or "").lower()
        transport = str(selected.get("transport") or "").lower()
        chips = [str(item).lower() for item in profile.match.get("chips", [])]
        transports = [str(item).lower() for item in profile.match.get("transports", [])]
        if chip and chips and chip not in chips:
            raise self.server.error(f"Profile {profile_id} is for {', '.join(chips)}, not {chip}.")
        if transport != "dfu" and transport and transports and transport not in transports:
            raise self.server.error(f"Profile {profile_id} does not support {transport}.")
        atomic_write_json(discovery_path, discovery)

        result = await self._run_json(
            [
                *self._base_command(),
                "confirm-device",
                "--devices-path",
                self.devices_path,
                "--discovery-json",
                str(discovery_path),
                "--device",
                device_id,
                "--profile",
                profile_id,
                *(["--cartographer-revision", web_request.get_str("cartographer_revision", "")]
                  if "cartographer" in profile_id.lower() or web_request.get_str("cartographer_revision", "") else []),
            ]
        )
        return {"status": "ok", "result": result}

    async def _handle_get_profile(self, web_request: Any) -> dict[str, Any]:
        profile = get_profile(load_profiles(self._profile_paths()), web_request.get_str("profile_id"))
        return {
            "id": profile.id,
            "custom": is_custom_profile(profile, self.custom_profile_dir),
            "fields": profile_fields(profile),
        }

    async def _handle_profile_options(self, web_request: Any) -> dict[str, Any]:
        return {"processors": processor_options()}

    async def _handle_save_profile(self, web_request: Any) -> dict[str, Any]:
        if (self.active_task and not self.active_task.done()) or is_active(read_operation(self.cache_path)):
            raise self.server.error("A firmware operation is running. Save the profile after it finishes.")
        try:
            fields = json.loads(web_request.get_str("fields_json"))
            result = save_custom_profile(
                self._profile_paths(),
                self.custom_profile_dir,
                fields,
                template_id=web_request.get_str("template_id", "") or None,
                profile_id=web_request.get_str("profile_id", "") or None,
            )
        except (ValueError, OSError, json.JSONDecodeError) as exc:
            raise self.server.error(str(exc)) from exc
        return {"status": "ok", "profile": result}

    async def _handle_compare_firmware_ref(self, web_request: Any) -> dict[str, Any]:
        return await self._run_json([
            *self._base_command(), "switch-firmware-ref", "--firmware-ref", web_request.get_str("firmware_ref"),
            "--klipper-path", self.klipper_path, "--kalico-path", self.kalico_path,
        ])

    async def _handle_switch_firmware_ref(self, web_request: Any) -> dict[str, Any]:
        await self._ensure_not_printing()
        firmware_ref = web_request.get_str("firmware_ref")
        expected_current = web_request.get_str("expected_current", "")
        expected_selected = web_request.get_str("expected_selected", "")
        if not expected_current or not expected_selected:
            raise self.server.error("Review the revision comparison before switching versions.")
        return await self._start_operation("switch_firmware_ref", None,
            [
                *self._base_command(),
                "switch-firmware-ref",
                "--firmware-ref",
                firmware_ref,
                "--klipper-path",
                self.klipper_path,
                "--kalico-path",
                self.kalico_path,
                "--restart-host",
                "--moonraker-url",
                self.moonraker_url,
                "--expected-current",
                expected_current,
                "--expected-selected",
                expected_selected,
                "--execute",
            ]
        )

    async def _handle_cartographer_usb_to_can(self, web_request: Any) -> dict[str, Any]:
        await self._ensure_not_printing()
        device_id = web_request.get_str("device_id", "cartographer")
        phase = web_request.get_str("phase", "deploy_katapult")
        firmware_version = web_request.get_str("firmware_version", "")
        flavour = web_request.get_str("flavour", "full")
        device_serial = web_request.get_str("device_serial", "")
        canbus_uuid = web_request.get_str("canbus_uuid", "")
        conversion_id = web_request.get_str("conversion_id", "")
        hardware_revision = None
        if phase == "flash_can" and not firmware_version:
            raise self.server.error("Select the exact Cartographer firmware version before confirming the CAN write.")
        if phase == "deploy_katapult":
            inventory = await self._run_json([*self._status_command(), "--configured-only"])
            selected = next((device for device in inventory.get("devices", []) if device.get("id") == device_id), None)
            if (not selected or selected.get("transport") != "usb" or selected.get("serial") != device_serial
                    or not re.search(r"cartographer\s+v4\b", str(selected.get("firmware_version", "")), re.I)
                    or selected.get("detected_chip") != "stm32g431xx"):
                raise self.server.error("Select a connected, runtime-identified Cartographer V4 USB probe.")
            from .cartographer_hardware import validate_revision
            from .devices import require_live_identity
            saved = devices_by_id(load_devices(self.repo_path / self.devices_path)).get(device_id) or {}
            require_live_identity(selected, saved)
            hardware_revision = saved.get("cartographer_revision")
            validate_revision(hardware_revision, selected)
        command = [
            *self._base_command(),
            "cartographer-usb-to-can",
            "--cartographer-firmware-path",
            self.cartographer_firmware_path,
            "--katapult-path",
            self.katapult_path,
            "--klipper-path",
            self.klipper_path,
            "--can-interface",
            self.can_interface,
            "--can-bitrate",
            self.can_bitrate,
            "--phase",
            phase,
            "--device-id",
            device_id,
            "--flavour",
            flavour,
            "--execute",
        ]
        if firmware_version:
            command.extend(["--firmware-version", firmware_version])
        if hardware_revision:
            command.extend(["--hardware-revision", hardware_revision])
        if device_serial:
            command.extend(["--device-serial", device_serial])
        if canbus_uuid:
            command.extend(["--canbus-uuid", canbus_uuid])
        if conversion_id:
            command.extend(["--conversion-id", conversion_id])
        command.extend(["--build-root", self.build_root])
        return await self._start_operation("cartographer_usb_to_can", device_id, command)

    async def _handle_cartographer_dfu_flash(self, web_request: Any) -> dict[str, Any]:
        await self._ensure_not_printing()
        device_id = web_request.get_str("device_id", "cartographer_dfu")
        firmware_version = web_request.get_str("firmware_version")
        target_protocol = web_request.get_str("target_protocol")
        flavour = web_request.get_str("flavour", "full")
        probe_version = web_request.get_str("probe_version")
        hardware_revision = web_request.get_str("hardware_revision", "")
        from .cartographer_hardware import validate_revision_firmware
        spec = validate_revision_firmware(hardware_revision, {}, firmware_version)
        if spec["family"] != probe_version:
            raise self.server.error("Cartographer hardware revision and firmware family do not match.")
        if probe_version not in {"v3", "v4"}:
            raise self.server.error("Select the exact Cartographer hardware revision before DFU flashing.")
        return await self._start_operation("cartographer_dfu_flash", device_id,
            [
                *self._base_command(),
                "cartographer-dfu-flash",
                "--cartographer-firmware-path",
                self.cartographer_firmware_path,
                "--firmware-version",
                firmware_version,
                "--target-protocol",
                target_protocol,
                "--probe-version",
                probe_version,
                "--hardware-revision",
                hardware_revision,
                "--flavour",
                flavour,
                "--can-bitrate",
                self.can_bitrate,
                "--dfu-device-id",
                device_id,
                "--moonraker-url",
                self.moonraker_url,
                "--execute",
            ]
        )

    async def _handle_dfu_flash(self, web_request: Any) -> dict[str, Any]:
        await self._ensure_not_printing()
        device_id = web_request.get_str("device_id")
        profile_id = web_request.get_str("profile_id")
        firmware_kind = web_request.get_str("firmware_kind")
        communication = web_request.get_str("communication")
        usb_bootloader = web_request.get_str("usb_bootloader", "")
        if usb_bootloader and (firmware_kind != "klipper" or device_id != usb_bootloader
                               or not re.fullmatch(r"usb-[Kk]atapult_[A-Za-z0-9_-]+", usb_bootloader)):
            raise self.server.error("Select the exact USB Katapult serial device.")
        return await self._start_operation("dfu_flash", device_id,
            [
                *self._base_command(),
                "dfu-flash",
                "--profile",
                profile_id,
                "--firmware-kind",
                firmware_kind,
                *(["--usb-bootloader", usb_bootloader] if usb_bootloader else []),
                "--communication",
                communication,
                *self._profile_args(),
                "--klipper-path",
                self.klipper_path,
                "--kalico-path",
                self.kalico_path,
                "--katapult-path",
                self.katapult_path,
                "--build-root",
                self.build_root,
                "--can-bitrate",
                self.can_bitrate,
                "--dfu-device-id",
                device_id,
                "--moonraker-url",
                self.moonraker_url,
                "--execute",
            ]
        )

    async def _handle_build(self, web_request: Any) -> dict[str, Any]:
        device_id = web_request.get_str("device_id")
        firmware_ref = web_request.get_str("firmware_ref", "current")
        discovery_path = await self._ensure_discovery()
        discovery = json.loads(discovery_path.read_text())
        device = next((item for item in discovery.get("devices", []) if item.get("id") == device_id), None)
        if not device:
            raise self.server.error("Selected device is missing from discovery.")
        bitrate = self.can_bitrate
        if device.get("transport") == "can":
            bitrate = await asyncio.to_thread(interface_bitrate, device.get("can_interface"))
        return await self._start_operation("build", device_id,
            [
                *self._base_command(),
                "build-firmware",
                "--device",
                device_id,
                "--firmware-ref",
                firmware_ref,
                "--can-bitrate",
                bitrate,
                "--devices-path",
                self.devices_path,
                "--discovery-json",
                str(discovery_path),
                *self._profile_args(),
                "--klipper-path",
                self.klipper_path,
                "--kalico-path",
                self.kalico_path,
                "--build-root",
                self.build_root,
                "--artifact-root",
                self.artifact_root,
                "--execute",
            ]
        )

    async def _handle_update_legacy(self, web_request: Any) -> dict[str, Any]:
        await self._ensure_not_printing()
        device_id = web_request.get_str("device_id")
        if not device_id or sanitize_path_part(device_id) != device_id or device_id in {".", ".."}:
            raise self.server.error("Invalid device ID.")
        command = [*self._base_command(), "build-firmware", "--device", device_id,
                   "--firmware-ref", "current", "--devices-path", self.devices_path,
                   "--discovery-json", str(self.repo_path / "discovery.json"), *self._profile_args(),
                   "--klipper-path", self.klipper_path, "--kalico-path", self.kalico_path,
                   "--build-root", self.build_root, "--artifact-root", self.artifact_root,
                   "--can-bitrate", self.can_bitrate, "--execute"]
        return await self._start_operation("legacy_update", device_id, command)

    async def _validate_legacy_device(self, device_id: str) -> dict[str, Any]:
        discovery = await self._run_json(self._discover_command())
        device = next((item for item in discovery.get("devices", []) if item.get("id") == device_id), None)
        saved = devices_by_id(load_devices(self.repo_path / self.devices_path)).get(device_id)
        if not device or not saved or saved.get("confirmed_by_user") is not True:
            raise RuntimeError("Device and its hardware profile must be explicitly confirmed.")
        profile = get_profile(load_profiles(self._profile_paths()), str(saved.get("confirmed_profile") or ""))
        if not automatic_build_ready(profile.build) or device.get("vendor_firmware"):
            raise RuntimeError("This profile is not ready for a standard firmware build.")
        if not device.get("firmware_version") or device.get("mcu_kconfig") is not None:
            raise RuntimeError("A connected legacy MCU without embedded build configuration is required.")
        source = first_available_source((discovery.get("firmware_source") or {}).get("repositories") or {})
        if not source or not source_supports_embedded_config(source.get("path")):
            raise RuntimeError("The current firmware source does not provide embedded MCU configuration; update the host source before flashing.")
        transport = device.get("transport")
        supported_transports = [str(value).lower() for value in profile.match.get("transports", [])]
        if transport not in supported_transports:
            raise RuntimeError("The connected device transport is not supported by the confirmed profile.")
        communication = profile.build.get("communication")
        if (transport == "can" and communication not in {"canbus", "usb_to_canbus_bridge"}) or (
            transport == "usb" and communication != "usb"
        ):
            raise RuntimeError("The confirmed firmware communication does not match the connected device.")
        identity_key = "canbus_uuid" if transport == "can" else "serial" if transport == "usb" else None
        if not identity_key or not saved.get(identity_key) or saved.get(identity_key) != device.get(identity_key):
            raise RuntimeError("Device identity does not match its confirmed configuration.")
        if transport == "can":
            interface = str(device.get("can_interface") or "")
            if saved.get("can_interface") and saved.get("can_interface") != interface:
                raise RuntimeError("CAN interface differs from the confirmed device.")
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}", interface):
                raise RuntimeError("Invalid CAN interface.")
            try:
                link = await asyncio.to_thread(subprocess.run, ["ip", "-details", "link", "show", "dev", interface],
                                               capture_output=True, text=True, timeout=5, check=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise RuntimeError(f"Cannot verify CAN bitrate: {exc}") from exc
            match = re.search(r"\bbitrate\s+(\d+)\b", link.stdout)
            if link.returncode or not match or match.group(1) != str(self.can_bitrate):
                raise RuntimeError(f"CAN bitrate cannot be verified or differs from build setting {self.can_bitrate}.")
        chip = str(device.get("detected_chip") or "").lower()
        if not chip or chip not in [str(value).lower() for value in profile.match.get("chips", [])]:
            raise RuntimeError("The connected MCU chip does not match the confirmed profile.")
        method = str(profile.flash.get("method") or "")
        if (transport == "can" and method not in {"can_katapult", "usb_katapult_or_make_flash"}) or (
            transport == "usb" and method not in {"klipper_make_flash_usb", "usb_make_flash"}
        ):
            raise RuntimeError("The confirmed profile has no supported automatic flash method for this device.")
        atomic_write_json(self.repo_path / "discovery.json", discovery)
        return {"id": device_id, "identity": device[identity_key], "profile": profile.id, "chip": chip}

    async def _handle_flash(self, web_request: Any) -> dict[str, Any]:
        await self._ensure_not_printing()
        device_id = web_request.get_str("device_id")
        firmware_ref = web_request.get_str("firmware_ref", "current")
        artifact_manifest = (
            self.repo_path
            / self.build_root
            / sanitize_path_part(device_id)
            / sanitize_path_part(firmware_ref)
            / "artifact.json"
        )
        if firmware_ref == "last_good":
            artifact_manifest = self.repo_path / self.build_root / sanitize_path_part(device_id) / "last-good" / "artifact.json"
        elif firmware_ref.startswith("history:"):
            digest = firmware_ref.removeprefix("history:")
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise self.server.error("Invalid firmware history reference.")
            artifact_manifest = self.repo_path / self.build_root / sanitize_path_part(device_id) / "history" / digest / "artifact.json"
        return await self._start_operation("flash", device_id,
            [
                *self._base_command(),
                "flash-firmware",
                "--device",
                device_id,
                "--devices-path",
                self.devices_path,
                "--discovery-json",
                str(await self._ensure_discovery()),
                *self._profile_args(),
                "--katapult-path",
                self.katapult_path,
                "--artifact-manifest",
                str(artifact_manifest),
                "--moonraker-url",
                self.moonraker_url,
                "--execute",
            ]
        )

    async def _handle_cartographer_flash(self, web_request: Any) -> dict[str, Any]:
        await self._ensure_not_printing()
        device_id = web_request.get_str("device_id")
        firmware_version = web_request.get_str("firmware_version")
        flavour = web_request.get_str("flavour", "full")
        target_protocol = web_request.get_str("target_protocol", "")
        command = [
            *self._base_command(),
            "cartographer-flash",
            "--device",
            device_id,
            "--firmware-version",
            firmware_version,
            "--flavour",
            flavour,
            "--devices-path",
            self.devices_path,
            "--discovery-json",
            str(await self._ensure_discovery()),
            "--cartographer-firmware-path",
            self.cartographer_firmware_path,
            "--katapult-path",
            self.katapult_path,
            "--klipper-path",
            self.klipper_path,
            "--can-bitrate",
            self.can_bitrate,
            "--execute",
        ]
        if target_protocol:
            command.extend(["--target-protocol", target_protocol])
        return await self._start_operation("cartographer_flash", device_id, command)

    async def _handle_verify(self, web_request: Any) -> dict[str, Any]:
        device_id = web_request.get_str("device_id")
        return await self._run_json(
            [
                *self._base_command(),
                "verify-device",
                "--device",
                device_id,
                "--printer-cfg",
                self.printer_cfg,
                "--serial-dir",
                self.serial_dir,
                *self._profile_args(),
                "--can-interface",
                self.can_interface,
                "--katapult-path",
                self.katapult_path,
                "--klipper-path",
                self.klipper_path,
                "--kalico-path",
                self.kalico_path,
                "--devices-path",
                self.devices_path,
            ]
        )

    async def _ensure_discovery(self) -> Path:
        discovery_path = self.repo_path / "discovery.json"
        discovery = await self._run_json(self._discover_command())
        atomic_write_json(discovery_path, discovery)
        return discovery_path

    async def _ensure_not_printing(self) -> None:
        state = await asyncio.to_thread(self._query_print_state)
        if state in {"printing", "paused"}:
            raise self.server.error("MCU firmware changes are blocked while the printer is printing or paused.")
        if state == "unknown":
            raise self.server.error(
                "Cannot verify printer state. Firmware changes are blocked until Moonraker reports that the printer is idle."
            )

    def _query_print_state(self) -> str:
        objects = ["print_stats", "idle_timeout"]
        query = "&".join(quote(item, safe="") for item in objects)
        url = self.moonraker_url.rstrip("/") + "/printer/objects/query?" + query
        try:
            with urlopen(url, timeout=3) as response:
                payload = json.loads(response.read().decode())
        except Exception:
            return "unknown"

        result = payload.get("result", payload)
        status = result.get("status", {}) if isinstance(result, dict) else {}
        print_state = str(status.get("print_stats", {}).get("state") or "").lower()
        idle_state = str(status.get("idle_timeout", {}).get("state") or "").lower()
        if print_state in {"printing", "paused"} or idle_state in {"printing", "paused"}:
            return "printing"
        return print_state or idle_state or "unknown"

    def _status_command(self) -> list[str]:
        return [
            *self._base_command(),
            "status",
            "--printer-cfg",
            self.printer_cfg,
            "--serial-dir",
            self.serial_dir,
            *self._profile_args(),
            "--custom-profile-dir",
            str(self.custom_profile_dir),
            "--can-interface",
            self.can_interface,
            "--can-bitrate",
            self.can_bitrate,
            "--katapult-path",
            self.katapult_path,
            "--klipper-path",
            self.klipper_path,
            "--kalico-path",
            self.kalico_path,
            "--devices-path",
            self.devices_path,
            "--build-root",
            self.build_root,
            "--artifact-root",
            self.artifact_root,
            "--cartographer-firmware-path",
            self.cartographer_firmware_path,
        ]

    def _discover_command(self) -> list[str]:
        return [
            *self._base_command(),
            "discover",
            "--printer-cfg",
            self.printer_cfg,
            "--serial-dir",
            self.serial_dir,
            *self._profile_args(),
            "--can-interface",
            self.can_interface,
            "--can-bitrate",
            self.can_bitrate,
            "--katapult-path",
            self.katapult_path,
            "--klipper-path",
            self.klipper_path,
            "--kalico-path",
            self.kalico_path,
            "--devices-path",
            self.devices_path,
            "--cartographer-firmware-path",
            self.cartographer_firmware_path,
        ]

    def _base_command(self) -> list[str]:
        python = sys.executable or "python3"
        return [python, "-m", "mcu_update_manager.cli"]

    def _profile_args(self) -> list[str]:
        return ["--profiles", *self._profile_paths()]

    def _profile_paths(self) -> list[str]:
        paths = []
        for item in self.profile_dirs.split(","):
            if not item.strip():
                continue
            path = Path(item.strip()).expanduser()
            paths.append(str(path if path.is_absolute() else self.repo_path / path))
        custom = str(self.custom_profile_dir)
        if custom not in paths:
            paths.append(custom)
        return paths

    async def _run_json(self, command: list[str]) -> dict[str, Any]:
        if any(part in {"discover", "status", "verify-device"} for part in command) and not _operation_lock_owned.get():
            with aldis_operation_lock():
                return await self._run_json_unlocked(command)
        return await self._run_json_unlocked(command)

    async def _run_json_unlocked(self, command: list[str]) -> dict[str, Any]:
        process = await asyncio.create_subprocess_exec(
            *command,
            cwd=self.repo_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await process.communicate()
        except asyncio.CancelledError:
            process.terminate()
            await process.wait()
            raise
        if process.returncode != 0:
            stdout_text = stdout.decode(errors="replace").strip()
            stderr_text = stderr.decode(errors="replace").strip()
            detail = stderr_text or stdout_text or "no output"
            raise self.server.error(
                "\n".join(
                    [
                        f"mcu-update-manager command failed with exit code {process.returncode}.",
                        f"Command: {' '.join(command)}",
                        f"Output: {detail}",
                    ]
                )
            )

        try:
            return json.loads(stdout.decode())
        except json.JSONDecodeError as exc:
            raise self.server.error(f"Invalid mcu-update-manager JSON output: {exc}") from exc

    async def _start_operation(self, action: str, device_id: str | None, command: list[str]) -> dict[str, Any]:
        from .worker import worker_ready, SETTINGS
        if not worker_ready(self.cache_path):
            raise self.server.error("The supervised mcu-update-manager worker is not running. Install/start the worker service before changing firmware or sources.")
        if device_id is not None:
            from .path_safety import device_component
            device_component(device_id)
        if action == "flash":
            command = [*command, *self._flash_location_args()]
        cached = read_operation(self.cache_path)
        if cached and cached.get("status") == "interrupted" and cached.get("action") in {
            "flash", "legacy_update", "dfu_flash", "cartographer_flash",
            "cartographer_dfu_flash", "cartographer_usb_to_can",
        }:
            raise self.server.error("A firmware write was interrupted. Verify and recover the physical device before resetting the operation journal; automatic retry is blocked.")
        if (self.active_task and not self.active_task.done()) or is_active(cached):
            raise self.server.error("Another mcu-update-manager operation is already running.")

        if action in {"flash", "legacy_update", "dfu_flash", "cartographer_flash", "cartographer_dfu_flash", "cartographer_usb_to_can"}:
            request = _write_request.get()
            if request is None:
                raise self.server.error("A server-confirmed flash plan is required.")
            snapshot = await asyncio.to_thread(self._flash_plan_snapshot, action, device_id, command)
            token = request.get_str("confirmation_token", "")
            if not token:
                return {"status": "confirmation_required", "confirmation_token": self.confirmed_plans.issue(snapshot),
                        "source_commit": snapshot.get("instance", {}).get("commit", ""),
                        "summary": f"Confirm {action} for {device_id}.\n\n" + " ".join(command[3:]),
                        "fingerprint": self.confirmed_plans.fingerprint(snapshot)}
            self.confirmed_plans.consume(token, snapshot)

        if (self.active_task and not self.active_task.done()) or is_active(read_operation(self.cache_path)):
            raise self.server.error("Another operation started while the plan was being checked.")

        operation = new_operation(action, device_id)
        inventory = read_operation(self.repo_path / 'cache/last-status.json') or {}
        devices = inventory.get('devices', [])
        device = next((item for item in (devices if isinstance(devices, list) else [])
                       if isinstance(item, dict) and item.get('id') == device_id), {})
        ref_index = command.index('--firmware-ref') + 1 if '--firmware-ref' in command else 0
        operation['history_context'] = {'before_version': device.get('firmware_version', ''),
                                        'profile_id': device.get('confirmed_profile', ''),
                                        'target_ref': command[ref_index] if ref_index and ref_index < len(command) else ''}
        if action in {"flash", "legacy_update", "dfu_flash", "cartographer_flash", "cartographer_dfu_flash", "cartographer_usb_to_can"}:
            operation["confirmed_plan"] = self.confirmed_plans.fingerprint(snapshot)
        operation["worker_command"] = command
        operation["worker_settings"] = {key: str(getattr(self, key)) for key in SETTINGS}
        write_operation(self.cache_path, operation)
        return {"status": "queued", "job_id": operation["job_id"], "job": operation}

    def _flash_location_args(self):
        return ["--build-root", getattr(self, "build_root", "builds"),
                "--artifact-root", getattr(self, "artifact_root", "artifacts"),
                "--klipper-path", getattr(self, "klipper_path", "~/klipper"),
                "--kalico-path", getattr(self, "kalico_path", "~/kalico")]

    def _flash_plan_snapshot(self, action, device_id, command):
        from .path_safety import contained_path
        from .instance_safety import verify_instance
        def path(value):
            candidate = Path(value).expanduser()
            return (candidate if candidate.is_absolute() else self.repo_path / candidate).resolve()
        def digest(file):
            return hashlib.sha256(file.read_bytes()).hexdigest()
        snapshot = {"action": action, "device": device_id, "command": command, "files": {}, "heads": {}}
        snapshot["instance"] = verify_instance(self.moonraker_url, self.printer_cfg, [self.klipper_path, self.kalico_path])
        for directory in self._profile_paths():
            for file in sorted(path(directory).rglob("*.yaml")):
                snapshot["files"][str(file)] = digest(file)
        devices = path(self.devices_path)
        snapshot["files"][str(devices)] = digest(devices) if devices.is_file() else None
        discovery = self.repo_path / "discovery.json"
        if discovery.exists():
            inventory = json.loads(discovery.read_text())
            row = next((row for row in inventory.get("devices", []) if row.get("id") == device_id), {})
            snapshot["identity"] = {key: row.get(key) for key in (
                "id", "transport", "serial", "canbus_uuid", "can_interface", "detected_chip", "confirmed_profile", "firmware_version")}
            if row.get("transport") == "can":
                snapshot["can_bitrate"] = interface_bitrate(row.get("can_interface"))
        if "--dfu-device-id" in command and "--usb-bootloader" not in command:
            from .dfu_target import select_dfu_port, DFU_ID
            selected = command[command.index("--dfu-device-id") + 1]
            identity = DFU_ID.fullmatch(selected)
            if not identity:
                raise ValueError("Select a currently connected DFU/BOOTSEL device.")
            # The identifier contains bus, device, vendor and product, in that order.
            parts = selected.split("_")
            snapshot["usb_port"] = select_dfu_port(selected, f"{parts[-2]}:{parts[-1]}")
        if "--usb-bootloader" in command:
            from .cartographer_usb import usb_port
            serial = command[command.index("--usb-bootloader") + 1]
            snapshot["usb_port"] = str(usb_port(str(Path("/dev/serial/by-id") / serial)))
            if not snapshot["usb_port"]:
                raise ValueError("The selected USB bootloader physical port cannot be verified.")
        if "--artifact-manifest" in command:
            from .manifest_safety import artifact_path
            from .path_safety import device_directory
            manifest = contained_path(path(self.build_root), path(command[command.index("--artifact-manifest") + 1]))
            data = json.loads(manifest.read_text())
            snapshot["files"][str(manifest)] = digest(manifest)
            for key in ("path", "elf_path"):
                file = artifact_path(path(data.get("artifact", {}).get(key, "")), device_directory(path(self.build_root), device_id), path(self.artifact_root))
                snapshot["files"][str(file)] = digest(file)
            source = path(data.get("firmware_source", {}).get("path", ""))
            if source not in {path(self.klipper_path), path(self.kalico_path)}:
                raise ValueError("Artifact refers to an unconfigured firmware source.")
        if action.startswith("cartographer"):
            from .cartographer import load_firmware_catalog
            from .path_safety import vendor_firmware_path
            vendor_root = path(self.cartographer_firmware_path)
            catalog = vendor_root / "firmware_list.csv"
            if catalog.exists():
                snapshot["files"][str(catalog)] = digest(catalog)
                selected_version = command[command.index("--firmware-version") + 1] if "--firmware-version" in command else None
                for entry in load_firmware_catalog(catalog):
                    if selected_version and entry.firmware_version.strip().removeprefix('v') == selected_version.strip().removeprefix('v'):
                        file = vendor_firmware_path(vendor_root, entry.path)
                        snapshot["files"][str(file)] = digest(file)
            for file in vendor_root.rglob("*deployer*.bin"):
                file = contained_path(vendor_root, file)
                snapshot["files"][str(file)] = digest(file)
            if action == "cartographer_usb_to_can" and "--phase" in command and command[command.index("--phase") + 1] == "deploy_katapult":
                deployer = vendor_firmware_path(vendor_root, "v4/katapult-deployer/katapult_deployer_v4_CAN_1M.bin")
                snapshot["files"][str(deployer)] = digest(deployer)
        for directory in (self.klipper_path, self.kalico_path, self.katapult_path, self.cartographer_firmware_path):
            root = path(directory)
            if root.exists():
                head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10, check=False)
                if head.returncode != 0:
                    raise ValueError(f"Firmware source is not an identifiable Git checkout: {root}")
                snapshot["heads"][str(root)] = head.stdout.strip()
        return snapshot

    async def _run_cached_operation(self, operation: dict[str, Any], command: list[str]) -> None:
        operation["status"] = "running"
        write_operation(self.cache_path, operation)
        lock_context = None
        try:
            async with self.operation_lock:
                lock_actions = {"switch_firmware_ref", "build", "flash", "legacy_update", "cartographer_flash",
                                "cartographer_usb_to_can", "cartographer_dfu_flash", "dfu_flash"}
                with aldis_operation_lock() if operation["action"] in lock_actions else nullcontext():
                    if operation["action"] in lock_actions:
                        lock_context = _operation_lock_owned.set(True)
                    if operation.get("confirmed_plan"):
                        snapshot = await asyncio.to_thread(self._flash_plan_snapshot, operation["action"], operation["device_id"], command)
                        if self.confirmed_plans.fingerprint(snapshot) != operation["confirmed_plan"]:
                            raise ValueError("Confirmed flash inputs changed before execution. No firmware was written; review a new plan.")
                    if operation["action"] in lock_actions - {"build"}:
                        from .flash_firmware import service_was_active
                        operation["prior_klipper_state"] = "active" if await asyncio.to_thread(service_was_active) else "inactive"
                        operation["phase"] = "preflight"
                        write_operation(self.cache_path, operation)
                    if operation["action"] in lock_actions - {"build"}:
                        await self._ensure_not_printing()
                    if operation["action"] == "legacy_update":
                        result = await self._run_legacy_update(operation, command)
                    else:
                        result = await self._run_json(command)
            status = operation_result_status(result)
            finish_operation(
                self.cache_path,
                operation,
                status=status,
                result=result,
                error=operation_result_error(result) if status in {"failed", "blocked"} else None,
            )
        except asyncio.CancelledError:
            finish_operation(self.cache_path, operation, status="interrupted", error="Operation was interrupted.")
            raise
        except Exception as exc:
            finish_operation(self.cache_path, operation, status="failed", error=str(exc))
        finally:
            if lock_context is not None:
                _operation_lock_owned.reset(lock_context)

    async def _run_legacy_update(self, operation: dict[str, Any], command: list[str]) -> dict[str, Any]:
        device_id = str(operation["device_id"])
        operation["phase"] = "checking"
        write_operation(self.cache_path, operation)
        before = await self._validate_legacy_device(device_id)
        operation["phase"] = "building"
        write_operation(self.cache_path, operation)
        result = await self._run_json(command)
        build = result.get("build") or {}
        if build.get("status") != "ok":
            return result
        try:
            running_version = await asyncio.to_thread(query_running_host_version, self.moonraker_url)
        except Exception as exc:
            raise RuntimeError(f"Cannot verify running host version: {exc}") from exc
        built_version = (result.get("firmware_source") or {}).get("current_version")
        if not running_version or running_version != built_version:
            raise RuntimeError("Built firmware version does not match the running host; flash was not started.")
        if not source_supports_embedded_config((result.get("firmware_source") or {}).get("path")):
            raise RuntimeError("The running firmware source does not provide embedded MCU configuration; update the host source before flashing.")
        manifest = build.get("artifact_manifest")
        if not manifest or not Path(str(manifest)).is_file():
            raise RuntimeError("Build succeeded without a valid artifact manifest; flash was not started.")
        await self._ensure_not_printing()
        after = await self._validate_legacy_device(device_id)
        if before != after:
            raise RuntimeError("The device or confirmed profile changed during the build; flash was not started.")
        operation["phase"] = "flashing"
        write_operation(self.cache_path, operation)
        flash_command = [*self._base_command(), "flash-firmware", "--device", device_id,
                         "--devices-path", self.devices_path, "--discovery-json", str(self.repo_path / "discovery.json"),
                         *self._profile_args(), "--katapult-path", self.katapult_path,
                         "--artifact-manifest", str(manifest), "--moonraker-url", self.moonraker_url, "--execute", *self._flash_location_args()]
        return await self._run_json(flash_command)

    async def close(self) -> None:
        if not self.active_task or self.active_task.done():
            return
        self.active_task.cancel()
        with suppress(asyncio.CancelledError):
            await self.active_task


def sanitize_path_part(value: str) -> str:
    from .prepare_build import sanitize_path_part as safe_part
    return safe_part(value)


def query_running_host_version(moonraker_url: str) -> str | None:
    with urlopen(moonraker_url.rstrip("/") + "/printer/info", timeout=5) as response:
        return json.load(response).get("result", {}).get("software_version")


def source_supports_embedded_config(path: str | None) -> bool:
    if not path:
        return False
    source = Path(path).expanduser()
    checks = (("klippy/mcu.py", "mcu_kconfig"), ("klippy/msgproto.py", "get_kconfig"),
              ("scripts/buildcommands.py", "kconfig"), ("Makefile", "savedefconfig"))
    try:
        return all(marker in (source / name).read_text(encoding="utf-8") for name, marker in checks)
    except (OSError, UnicodeError):
        return False


def operation_result_status(result: dict[str, Any]) -> str:
    nested = result.get("flash") if isinstance(result.get("flash"), dict) else None
    nested = nested or (result.get("build") if isinstance(result.get("build"), dict) else None)
    status = str((nested or {}).get("status") or result.get("status") or "")
    return status if status in {"ok", "failed", "blocked", "interrupted", "cancelled"} else "failed"


def operation_result_error(result: dict[str, Any]) -> str | None:
    nested = result.get("flash") if isinstance(result.get("flash"), dict) else None
    nested = nested or (result.get("build") if isinstance(result.get("build"), dict) else None)
    error = (nested or {}).get("error") or result.get("error") or result.get("message")
    return str(error) if error else None
