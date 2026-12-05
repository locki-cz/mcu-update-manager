#!/usr/bin/env python3
"""Read-only checks used before changing printer services."""

import json
from pathlib import Path
import sys
import subprocess
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def request(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    with urlopen(Request("http://127.0.0.1:7125" + path, data=data, headers=headers), timeout=10) as response:
        result = json.load(response)
    if not isinstance(result, dict) or "result" not in result:
        raise ValueError("Moonraker returned an unexpected response")
    return result["result"]


def check_printer_and_agent():
    objects = request("/printer/objects/query?print_stats")
    state = (objects.get("status", {}).get("print_stats") or {}).get("state")
    if state not in {"standby", "complete", "cancelled", "error"}:
        raise ValueError(f"printer is printing, paused, or its state is unavailable: {state!r}")

    try:
        operation = request("/machine/mcu_update_manager/operation")
    except HTTPError as exc:
        if exc.code != 404:
            raise
    else:
        if not isinstance(operation, dict):
            raise ValueError("MCU Update Manager operation status is invalid")
        job = operation.get("job")
        if job is not None and (not isinstance(job, dict) or job.get("status") not in {"queued", "running", "ok", "failed", "blocked", "interrupted", "cancelled"}):
            raise ValueError("MCU Update Manager operation status cannot be verified")
        if isinstance(job, dict) and job.get("status") in {"queued", "running"}:
            raise ValueError("MCU Update Manager is currently running an operation")

    agents = request("/server/extensions/list").get("agents")
    if not isinstance(agents, list):
        raise ValueError("Moonraker did not return an agent list")
    if not any(isinstance(agent, dict) and agent.get("name") == "aldis" for agent in agents):
        return False
    status = request("/server/extensions/request", {"agent": "aldis", "method": "status", "arguments": None})
    if not isinstance(status, dict) or status.get("api_version") != 1 or not isinstance(status.get("mcus"), list):
        raise ValueError("Aldis returned an unsupported or invalid status")
    run = status.get("run")
    if run is not None and (not isinstance(run, dict) or run.get("state") not in {"running", "finished"}):
        raise ValueError("Aldis operation status cannot be verified")
    if isinstance(run, dict) and run.get("state") == "running":
        raise ValueError("Aldis is currently updating firmware")
    return True


def cartographer_devices(status):
    """Report positive firmware identification, not a guess based on a name."""
    if not isinstance(status, dict) or status.get("api_version") != 1 or not isinstance(status.get("mcus"), list):
        raise ValueError("Aldis MCU inventory cannot be verified")
    return [entry for entry in status["mcus"] if isinstance(entry, dict)
            and "cartographer" in str(entry.get("running_version") or "").lower()]


def report_cartographer():
    status = request("/server/extensions/request", {"agent": "aldis", "method": "status", "arguments": None})
    devices = cartographer_devices(status)
    settings = request("/printer/objects/query?configfile")["status"]["configfile"]["settings"]
    configured = ("cartographer" in settings or
                  str(settings.get("scanner", {}).get("sensor", "")).lower() == "cartographer")
    if not devices and not configured:
        print("Cartographer: not detected in the active MCU inventory; disconnected devices may not be reported.")
        return
    print("Cartographer detected:", ", ".join(str(device.get("name") or "unknown") for device in devices))
    config = request("/server/config")["config"]
    registrations = [value for key, value in config.items()
                     if key.startswith("update_manager ") and isinstance(value, dict)]
    package_updates = [value for value in registrations
                       if value.get("type") == "python" and value.get("project_name") == "cartographer3d-plugin"]
    legacy_updates = [value for value in registrations
                      if str(value.get("origin", "")).rstrip("/") in {
                          "https://github.com/Cartographer3D/cartographer-klipper.git",
                          "https://github.com/Cartographer3D/cartographer-klipper"}]
    firmware_updates = [value for value in registrations
                        if str(value.get("origin", "")).rstrip("/") in {
                            "https://github.com/Cartographer3D/cartographer_firmware.git",
                            "https://github.com/Cartographer3D/cartographer_firmware"}]
    problems = []
    if package_updates:
        python = Path(package_updates[0].get("virtualenv", "~/klippy-env")).expanduser() / "bin/python"
        result = subprocess.run([str(python), "-c",
            "from importlib.metadata import version; print(version('cartographer3d-plugin'))"],
            capture_output=True, text=True, timeout=15)
        if result.returncode:
            problems.append("Cartographer Python plugin is registered but not installed in its virtualenv")
        else:
            print("Cartographer plugin:", result.stdout.strip())
    elif legacy_updates:
        plugin = Path(legacy_updates[0].get("path", "~/cartographer-klipper")).expanduser()
        if not (plugin / ".git").exists() or not (plugin / "scanner.py").is_file():
            problems.append("Legacy Cartographer plugin registration does not point to a complete checkout")
        else:
            print("Cartographer plugin: existing legacy installation (not migrated)")
    else:
        problems.append("Cartographer plugin update registration is missing")
    if not firmware_updates:
        problems.append("Cartographer firmware repository update registration is missing")
    else:
        firmware = Path(firmware_updates[0].get("path", "~/cartographer_firmware")).expanduser()
        if not (firmware / ".git").exists():
            problems.append("Cartographer firmware Git checkout is missing")
        else:
            remote = subprocess.run(["git", "-C", str(firmware), "remote", "get-url", "origin"],
                                    capture_output=True, text=True, timeout=15)
            expected = {"https://github.com/Cartographer3D/cartographer_firmware.git",
                        "https://github.com/Cartographer3D/cartographer_firmware"}
            if remote.returncode or remote.stdout.strip().rstrip("/") not in expected:
                problems.append("Cartographer firmware checkout has an unrecognized origin")
            else:
                print("Cartographer firmware repository:", firmware)
    if problems:
        raise ValueError("; ".join(problems) +
            ". Follow https://docs.cartographer3d.com/cartographer-probe/installation-and-setup/software-configuration/klipper-setup/ and rerun checks. No plugin migration or firmware flashing was performed.")
    print("Cartographer dependencies and update registrations verified; no firmware was flashed.")


def verify_manager_registration(config):
    registration = config.get("update_manager mcu-update-manager")
    if registration is None:
        registration = config.get("update_manager mcu_update_manager")
    if not isinstance(registration, dict):
        raise ValueError("MCU Update Manager registration is missing from Moonraker's active configuration")
    expected = {"type": "git_repo", "channel": "dev", "primary_branch": "main",
                "origin": "https://github.com/locki-cz/mcu-update-manager.git"}
    for key, value in expected.items():
        if registration.get(key) != value:
            raise ValueError(f"MCU Update Manager registration has unexpected {key}")
    path = Path(registration.get("path", "")).expanduser().resolve()
    if path != (Path.home() / "mcu-update-manager").resolve():
        raise ValueError("MCU Update Manager update path does not match the installation")
    print("MCU Update Manager: automatically registered with Moonraker Update Manager")


def main():
    try:
        if len(sys.argv) > 1 and sys.argv[1] == "registration":
            verify_manager_registration(request("/server/config")["config"])
            return 0
        if len(sys.argv) > 1 and sys.argv[1] == "cartographer":
            report_cartographer()
            return 0
        connected = check_printer_and_agent()
        if len(sys.argv) > 1 and sys.argv[1] == "require-agent" and not connected:
            raise ValueError("Aldis is not connected to Moonraker")
        print("connected" if connected else "absent")
    except (URLError, OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        print(f"Installation safety check failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
