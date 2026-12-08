#!/usr/bin/env python3
"""Activate the current backend without reviving an obsolete/missing include."""
from __future__ import annotations

import argparse
import ast
import configparser
from datetime import datetime
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from install_safety import request, report_cartographer
from mcu_update_manager.web_installation import unit_dependency, project_alias


def same_loader(source, canonical):
    def tree(value):
        result = ast.parse(value)
        if result.body and isinstance(result.body[0], ast.Expr) and isinstance(result.body[0].value, ast.Constant) and isinstance(result.body[0].value.value, str):
            result.body.pop(0)
        return ast.dump(result, include_attributes=False)
    return tree(source) == tree(canonical)


def select_config(home, repo):
    candidates = [home / 'printer_data/config/mcu-update-manager/mcu-update-manager.cfg',
                  home / 'printer_data/config/mcu_update_manager/mcu_update_manager.cfg',
                  repo / 'mcu_update_manager.cfg', repo / 'mcu-update-manager.cfg']
    for candidate in candidates:
        if not candidate.exists():
            continue
        if candidate.is_symlink():
            raise ValueError('Aliased backend configuration needs manual review.')
        text = candidate.read_text()
        parsed = configparser.RawConfigParser()
        parsed.read_string(text)
        if not parsed.has_section('mcu_update_manager') or any(section.startswith('include ') for section in parsed.sections()):
            raise ValueError('Backend configuration structure needs manual review.')
        configured = parsed.get('mcu_update_manager', 'repo_path', fallback='~/mcu-update-manager')
        configured_path = home / configured[2:] if configured.startswith('~/') else Path(configured)
        if configured_path.resolve() != repo.resolve() or not parsed.getboolean('mcu_update_manager', 'enabled', fallback=True):
            raise ValueError('Existing backend configuration is disabled or belongs to another checkout.')
        return candidate, text
    raise ValueError('No valid backend configuration found; nothing was created from guesses.')


def attach_include(original, destination):
    include = f'[include {destination}]'
    if any(line.strip() == include for line in original.splitlines()):
        return original
    return original.rstrip() + '\n\n' + include + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if os.name != 'posix' or os.geteuid() == 0:
        raise ValueError('Run as your normal printer user, not root.')
    os.umask(0o077)
    home = Path.home()
    if REPO != home / 'mcu-update-manager':
        raise ValueError('Expected the maintained ~/mcu-update-manager checkout.')
    panel = runpy.run_path(str(REPO / 'scripts/install-panel.py'))
    run, idle, Changes = panel['run'], panel['idle'], panel['Changes']
    idle()
    configuration = request('/server/config')['config']
    active = configuration.get('mcu_update_manager')
    if active is not None and (not isinstance(active, dict) or Path(active.get('repo_path', '')).expanduser().resolve() != REPO):
        raise ValueError('Active backend belongs to a different checkout.')
    source, config_text = select_config(home, REPO)
    component = home / 'moonraker/moonraker/components/mcu_update_manager.py'
    entry = REPO / 'moonraker_component_entry.py'
    if component.is_symlink():
        if component.resolve() != entry:
            raise ValueError('Existing component link points to another checkout.')
    elif component.exists() and not same_loader(component.read_text(), entry.read_text()):
        raise ValueError('Existing component is not the known project loader; preserving it.')
    user = run('id', '-un', capture_output=True, text=True).stdout.strip()
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_-]*', user):
        raise ValueError('Unsupported service user.')
    python = home / 'moonraker-env/bin/python'
    worker = Path('/etc/systemd/system/mcu-update-manager-worker.service')
    command = f'ExecStart={python} -m mcu_update_manager.worker --journal {REPO}/cache/operation.json\n'
    panel['safe_root_file'](worker)
    new_worker = not worker.exists()
    if new_worker:
        load = subprocess.run(['systemctl', 'show', '-p', 'LoadState', '--value', 'mcu-update-manager-worker'], capture_output=True, text=True).stdout.strip()
        if load != 'not-found':
            raise ValueError('An unexpected worker unit exists elsewhere; it was not replaced.')
    elif '# Managed by mcu-update-manager\n' not in worker.read_text() or f'WorkingDirectory={REPO}\n' not in worker.read_text() or command not in worker.read_text():
        raise ValueError('Existing worker is not owned by this checkout.')
    alias = Path('/etc/systemd/system/mcu-update-manager.service')
    alias_existed = project_alias(alias, worker)
    report_cartographer()
    if args.dry_run:
        print('Backend plan: preserve settings from', source, '; ensure owned loader/worker and a valid include.')
        return
    run('sudo', '-v')
    backup = home / 'mcu-update-manager-backups' / ('backend-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    backup.mkdir(parents=True)
    print('Backend backup:', backup)
    changes = Changes(backup)
    conf = home / 'printer_data/config/moonraker.conf'
    destination = home / 'printer_data/config/mcu-update-manager/mcu-update-manager.cfg'
    services = home / 'printer_data/moonraker.asvc'
    was_active = subprocess.run(['systemctl', 'is-active', '--quiet', 'mcu-update-manager-worker'], check=False).returncode == 0
    was_enabled = subprocess.run(['systemctl', 'is-enabled', '--quiet', 'mcu-update-manager-worker'], check=False).returncode == 0
    linked = False
    idle()
    if source.read_text() != config_text:
        raise ValueError('Backend configuration changed during checks; retry after reviewing it.')
    if component.is_symlink() and component.resolve() != entry or component.exists() and not component.is_symlink() and not same_loader(component.read_text(), entry.read_text()):
        raise ValueError('Component loader changed during checks; nothing was overwritten.')
    try:
        if active is None:
            changes.write(destination, config_text.encode())
            changes.write(conf, attach_include(conf.read_text(), destination).encode())
        if not component.is_symlink():
            if component.exists():
                changes.remove(component)
            component.symlink_to(entry)
            linked = True
        if new_worker:
            content = (f'# Managed by mcu-update-manager\n[Unit]\nDescription=mcu-update-manager operation worker\nAfter=moonraker.service\n\n'
                       f'[Service]\nType=simple\nUser={user}\nWorkingDirectory={REPO}\nUMask=0077\n{command}'
                       'Restart=on-failure\nRestartSec=5\nKillMode=mixed\nTimeoutStopSec=infinity\n\n[Install]\nWantedBy=multi-user.target\n')
        else:
            content = worker.read_text()
        content = unit_dependency(content, 'Install', 'Alias', 'mcu-update-manager.service')
        if new_worker or content != worker.read_text():
            changes.write(worker, content.encode(), 0o644, True)
        lines = services.read_text().splitlines() if services.exists() else []
        for name in ('mcu-update-manager-worker', 'mcu-update-manager'):
            if name not in lines:
                lines.append(name)
        changes.write(services, ('\n'.join(lines) + '\n').encode())
        run('sudo', 'systemctl', 'daemon-reload')
        run('sudo', 'systemctl', 'enable', 'mcu-update-manager-worker')
        if not project_alias(alias, worker):
            raise ValueError('Project service alias was not created.')
        run('sudo', 'systemctl', 'restart', 'mcu-update-manager-worker')
        run('sudo', 'systemctl', 'restart', 'moonraker')
        for _ in range(40):
            try:
                protocol = request('/machine/mcu-update-manager/protocol')
                if protocol.get('api_version') == 2 and protocol.get('worker_ready') is True:
                    idle()
                    break
            except Exception:
                pass
            time.sleep(1)
        else:
            raise ValueError('The backend did not become ready; restoring the previous working Moonraker configuration.')
    except Exception:
        if new_worker:
            run('sudo', 'systemctl', 'disable', '--now', 'mcu-update-manager-worker')
        if linked:
            component.unlink(missing_ok=True)
        changes.rollback()
        if not alias_existed and alias.is_symlink():
            project_alias(alias, worker)
            run('sudo', 'rm', '--', alias)
        run('sudo', 'systemctl', 'daemon-reload')
        if not new_worker:
            run('sudo', 'systemctl', 'enable' if was_enabled else 'disable', 'mcu-update-manager-worker')
            run('sudo', 'systemctl', 'start' if was_active else 'stop', 'mcu-update-manager-worker')
        run('sudo', 'systemctl', 'restart', 'moonraker')
        raise
    print('Backend ready. Existing hardware settings/data were preserved; no firmware was flashed.')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('Backend setup stopped: ' + str(error), file=sys.stderr)
        sys.exit(1)
