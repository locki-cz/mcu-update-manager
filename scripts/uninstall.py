#!/usr/bin/env python3
"""Remove only an owned MCU Manager integration; preserve firmware tools and data."""
import argparse
from datetime import datetime
from pathlib import Path
import re
import shutil
import subprocess
import sys


def remove_integration(text, includes):
    lines = text.splitlines(keepends=True)
    result = []
    section = []

    def flush():
        if not section:
            return
        header = section[0].strip().lower()
        if header in {"[update_manager mcu_update_manager]", "[update_manager mcu-update-manager]"}:
            body = "".join(section)
            if not re.search(r"^origin:\s*https://github\.com/locki-cz/mcu-update-manager\.git\s*$", body, re.M):
                raise ValueError("Update Manager registration is not owned by this project.")
        else:
            result.extend(section)
        section.clear()

    for line in lines:
        if line.strip() in includes:
            continue
        if re.match(r"^\s*\[", line):
            flush()
        section.append(line)
    flush()
    return "".join(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Apply after safety and ownership checks; otherwise preview.")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    home = Path.home()
    conf = home / "printer_data/config/moonraker.conf"
    component = home / "moonraker/moonraker/components/mcu_update_manager.py"
    includes = {
        f"[include {home}/printer_data/config/mcu_update_manager/mcu_update_manager.cfg]",
        "[include ~/printer_data/config/mcu_update_manager/mcu_update_manager.cfg]",
        f"[include {repo}/mcu_update_manager.cfg]",
        "[include ~/mcu-update-manager/mcu_update_manager.cfg]",
    }
    original = conf.read_text()
    updated = remove_integration(original, includes)
    owned = component.is_symlink() and component.resolve() == repo / "moonraker_component_entry.py"
    if (component.exists() or component.is_symlink()) and not owned:
        raise ValueError("Moonraker component is not this checkout's entry symlink; manual review required.")
    print("Remove owned MCU Manager includes and update-manager registration.")
    print("Remove owned component symlink:", owned)
    print("Keep Aldis, Katapult, Cartographer, printer.cfg, user profiles, backups and this checkout.")
    print("Keep Mainsail files. Restore the pre-install UI backup separately to remove the compiled panel.")
    if not args.execute:
        print("Preview only. Add --execute to apply.")
        return
    subprocess.run([sys.executable, str(repo / "scripts/install_safety.py")], check=True)
    if conf.read_text() != original:
        raise ValueError("Moonraker configuration changed during checks; retry after reviewing it.")
    if component.is_symlink() and component.resolve() != repo / "moonraker_component_entry.py":
        raise ValueError("Component ownership changed during checks.")
    backup = home / "mcu-update-manager-backups" / ("uninstall-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    backup.mkdir(parents=True, exist_ok=False)
    shutil.copy2(conf, backup / "moonraker.conf")
    conf.write_text(updated)
    if owned:
        component.unlink()
    print("Backup:", backup)
    subprocess.run(["sudo", "systemctl", "restart", "moonraker"], check=True)
    print("MCU Manager backend integration removed. No firmware or dependencies were changed.")


if __name__ == "__main__":
    main()
