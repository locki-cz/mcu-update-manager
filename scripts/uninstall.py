#!/usr/bin/env python3
"""Remove only an owned MCU Manager integration; preserve firmware tools and data."""
import argparse
from datetime import datetime
from pathlib import Path
import re
import shutil
import subprocess
import sys
import os
import runpy


def remove_integration(text, includes):
    lines = text.splitlines(keepends=True)
    result = []
    section = []

    def flush():
        if not section:
            return
        header = section[0].strip().lower()
        if header == "[update_manager mcu-update-manager]":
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
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Apply after safety and ownership checks; otherwise preview.")
    parser.add_argument("--frontend-dir", "--mainsail-dir", dest="mainsail_dir", default="~/mainsail", help="Explicit Mainsail or Fluidd directory; must match the installation receipt.")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    home = Path.home()
    sys.path.insert(0, str(repo))
    from mcu_update_manager.ui_installation import prepare_ui_restore, restore_ui, write_files
    receipt = home / 'printer_data/config/mcu-update-manager/ui-installation.json'
    ui_plan = prepare_ui_restore(receipt, args.mainsail_dir, home / 'mcu-update-manager-backups') if receipt.exists() else None
    conf = home / "printer_data/config/moonraker.conf"
    component = home / "moonraker/moonraker/components/mcu_update_manager.py"
    worker_unit = Path('/etc/systemd/system/mcu-update-manager-worker.service')
    worker_owned = False
    if worker_unit.exists():
        unit = worker_unit.read_text()
        worker_owned = ('# Managed by mcu-update-manager' in unit
                        and f'WorkingDirectory={repo}\n' in unit
                        and f'ExecStart={home}/moonraker-env/bin/python -m mcu_update_manager.worker --journal {repo}/cache/operation.json\n' in unit)
        if not worker_owned:
            raise ValueError('Worker service ownership does not match this checkout; manual review required.')
    includes = {
        f"[include {home}/printer_data/config/mcu-update-manager/mcu-update-manager.cfg]",
        "[include ~/printer_data/config/mcu-update-manager/mcu-update-manager.cfg]",
        f"[include {repo}/mcu-update-manager.cfg]",
        "[include ~/mcu-update-manager/mcu-update-manager.cfg]",
    }
    original = conf.read_text()
    updated = remove_integration(original, includes)
    owned = component.is_symlink() and component.resolve() == repo / "moonraker_component_entry.py"
    if (component.exists() or component.is_symlink()) and not owned:
        raise ValueError("Moonraker component is not this checkout's entry symlink; manual review required.")
    print("Remove owned MCU Manager includes and update-manager registration.")
    print("Remove owned component symlink:", owned)
    print("Remove owned project worker service:", worker_owned)
    print("Keep Aldis, Katapult, Cartographer, printer.cfg, user profiles, backups and this checkout.")
    print("Restore pre-install frontend UI from a verified owned-file receipt:", ui_plan is not None)
    if ui_plan is None:
        print("No UI receipt found; legacy/manual UI files will not be overwritten. Restore their backup separately.")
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
    if ui_plan is not None:
        shutil.copy2(receipt, backup / 'ui-installation.json')
    services = home / 'printer_data/moonraker.asvc'
    services_before = services.read_bytes() if services.exists() else None
    worker_changed = False
    ui_changed = False
    restore_standalone = None
    if worker_owned:
        shutil.copy2(worker_unit, backup / 'mcu-update-manager-worker.service')
        if services.exists():
            shutil.copy2(services, backup / 'moonraker.asvc')
        was_enabled = subprocess.run(['systemctl', 'is-enabled', 'mcu-update-manager-worker.service'], capture_output=True, text=True, check=False).stdout.strip() == 'enabled'
        was_active = subprocess.run(['systemctl', 'is-active', 'mcu-update-manager-worker.service'], capture_output=True, text=True, check=False).stdout.strip() == 'active'
    try:
        standalone_receipt = home / 'printer_data/config/mcu-update-manager/standalone-installation.json'
        if standalone_receipt.exists():
            restore_standalone = runpy.run_path(str(repo / 'scripts/install-panel.py'))['remove_panel'](backup / 'standalone')
        if ui_plan is not None:
            restore_ui(ui_plan)
            ui_changed = True
        if worker_owned:
            if worker_unit.read_text() != unit:
                raise ValueError('Worker service changed during uninstall checks.')
            worker_changed = True
            subprocess.run(['sudo', 'systemctl', 'disable', '--now', 'mcu-update-manager-worker.service'], check=True)
            subprocess.run(['sudo', 'rm', '-f', str(worker_unit)], check=True)
            subprocess.run(['sudo', 'systemctl', 'daemon-reload'], check=True)
            if services.exists():
                services.write_text('\n'.join(line for line in services.read_text().splitlines() if line.strip() not in {'mcu-update-manager-worker', 'mcu-update-manager'}) + '\n')
        conf.write_text(updated)
        if owned:
            component.unlink()
        print("Backup:", backup)
        subprocess.run(["sudo", "systemctl", "restart", "moonraker"], check=True)
        if ui_plan is not None:
            receipt.unlink()
    except Exception as exc:
        recovery_errors = []
        def recover(callback):
            try:
                callback()
            except Exception as recovery_error:
                recovery_errors.append(str(recovery_error))
        recover(lambda: conf.write_text(original))
        if restore_standalone is not None:
            recover(restore_standalone)
        if owned and not component.exists() and not component.is_symlink():
            recover(lambda: component.symlink_to(repo / 'moonraker_component_entry.py'))
        if services_before is not None:
            recover(lambda: services.write_bytes(services_before))
        if ui_changed:
            recover(lambda: write_files(ui_plan['before'], ui_plan['before_modes']))
            if not receipt.exists():
                recover(lambda: shutil.copy2(backup / 'ui-installation.json', receipt))
        if worker_changed:
            recover(lambda: subprocess.run(['sudo', 'install', '-m', '644', '/dev/stdin', str(worker_unit)], input=unit.encode(), check=True))
            recover(lambda: subprocess.run(['sudo', 'systemctl', 'daemon-reload'], check=True))
            recover(lambda: subprocess.run(['sudo', 'systemctl', 'enable' if was_enabled else 'disable', 'mcu-update-manager-worker.service'], check=True))
            recover(lambda: subprocess.run(['sudo', 'systemctl', 'start' if was_active else 'stop', 'mcu-update-manager-worker.service'], check=True))
        recover(lambda: subprocess.run(['sudo', 'systemctl', 'restart', 'moonraker'], check=True))
        raise RuntimeError(f'Uninstall failed; rollback attempted. Backup: {backup}. Recovery errors: {recovery_errors}') from exc
    print("MCU Manager backend integration removed. No firmware or dependencies were changed.")


if __name__ == "__main__":
    main()
