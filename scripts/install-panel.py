#!/usr/bin/env python3
"""Install the standalone navigation/static UI; never flash firmware or restart Klipper."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import urlopen

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from mcu_update_manager.path_safety import contained_path
from mcu_update_manager.web_installation import (
    BEGIN, ORIGIN, SNIPPET, URL, distribution_files, extract_official_ui,
    navigation, nginx_site, snippet, updater, verify_embedded_ownership, unit_dependency, project_alias,
)
from install_safety import check_printer_and_agent, request, report_cartographer

OFFICIAL = {
    'mainsail': ('v2.19.0', 'mainsail-crew/mainsail', 'c4d9d96f89851c6ae0709c2f20725447f3fe8c57cf193869b0083441bd93378a'),
    'fluidd': ('v1.38.1', 'fluidd-core/fluidd', 'eea2b7e95dbe4b1ddec4fc97547a36fd8aeac411070ad86f6cd77d67ddb57bc6'),
}


def run(*arguments, **kwargs):
    return subprocess.run(list(map(str, arguments)), check=True, **kwargs)


def idle():
    if not check_printer_and_agent():
        raise ValueError('Aldis is not connected; cannot verify that firmware updates are idle.')
    # Older local builds used the underscore namespace. Do not ignore their jobs.
    try:
        result = request('/machine/mcu_update_manager/operation')
    except HTTPError as error:
        if error.code != 404:
            raise
    else:
        job = result.get('job') or result.get('operation')
        if result.get('status') in {'running', 'queued'} or isinstance(job, dict) and job.get('status') in {'running', 'queued'}:
            raise ValueError('An older MCU Manager is running a firmware operation.')


def safe_root_file(path):
    path = Path(path)
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError(f'Privileged destination must not be a symlink: {path}')
    for candidate in (path.parent, path) if path.exists() else (path.parent,):
        info = candidate.stat()
        if info.st_uid != 0 or info.st_mode & 0o022:
            raise ValueError(f'Privileged destination is not root-controlled: {candidate}')


class Changes:
    def __init__(self, backup):
        self.backup = backup
        self.saved = {}

    def write(self, path, data, mode=0o600, privileged=False):
        path = Path(path)
        if path.is_symlink():
            raise ValueError(f'Refusing to overwrite a symlink: {path}')
        if path not in self.saved:
            previous = (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else None
            self.saved[path] = (previous, privileged)
            if previous:
                (self.backup / f'file-{len(self.saved)}').write_bytes(previous[0])
            (self.backup / 'files.json').write_text(json.dumps({str(key): {'backup': f'file-{i}', 'existed': value[0] is not None}
                for i, (key, value) in enumerate(self.saved.items(), 1)}, indent=2))
        if privileged:
            safe_root_file(path)
            run('sudo', 'install', '-m', f'{mode:04o}', '/dev/stdin', path, input=data)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix='.mcu-install-')
            try:
                with os.fdopen(descriptor, 'wb') as output:
                    output.write(data)
                os.chmod(temporary, mode)
                os.replace(temporary, path)
            finally:
                Path(temporary).unlink(missing_ok=True)

    def rollback(self):
        for path, (previous, privileged) in reversed(list(self.saved.items())):
            if previous:
                data, mode = previous
                if privileged:
                    run('sudo', 'install', '-m', f'{mode:04o}', '/dev/stdin', path, input=data)
                else:
                    path.write_bytes(data)
                    path.chmod(mode)
            elif privileged and path.exists():
                safe_root_file(path)
                run('sudo', 'rm', '--', path)
            else:
                path.unlink(missing_ok=True)

    def remove(self, path, privileged=False):
        path = Path(path)
        if path.exists():
            self.write(path, path.read_bytes(), path.stat().st_mode & 0o777, privileged)
            if privileged:
                safe_root_file(path)
                run('sudo', 'rm', '--', path)
            else:
                path.unlink()


def remove_panel(backup):
    home = Path.home()
    receipt = home / 'printer_data/config/mcu-update-manager/standalone-installation.json'
    if not receipt.exists():
        return None
    idle()
    data = json.loads(receipt.read_text())
    if data.get('schema') != 1 or data.get('root') != str(REPO / 'ui') or not isinstance(data.get('sites'), list) or not 1 <= len(data['sites']) <= 4:
        raise ValueError('Standalone receipt does not match this checkout.')
    site_updates = {}
    for name in data['sites']:
        path = Path(name)
        if path.parent != Path('/etc/nginx/sites-available'):
            raise ValueError('Unexpected nginx site in receipt.')
        safe_root_file(path)
        site_updates[path] = nginx_site(path.read_text(), remove=True)
    if Path(SNIPPET).exists() and Path(SNIPPET).read_text() != snippet(REPO / 'ui'):
        raise ValueError('The standalone nginx snippet changed; review it before removing.')
    unit = Path('/etc/systemd/system/mcu-update-manager-web.service')
    if unit.exists() and ('# Managed by mcu-update-manager standalone\n' not in unit.read_text() or
            f'WorkingDirectory={REPO}\n' not in unit.read_text() or
            f'ExecStart={home}/moonraker-env/bin/python -m mcu_update_manager.web_server --root {REPO}/ui --port 7143\n' not in unit.read_text()):
        raise ValueError('Web service is not owned by this installation.')
    backup.mkdir(parents=True)
    changes = Changes(backup)
    active = subprocess.run(['systemctl', 'is-active', '--quiet', 'mcu-update-manager-web'], check=False).returncode == 0
    enabled = subprocess.run(['systemctl', 'is-enabled', '--quiet', 'mcu-update-manager-web'], check=False).returncode == 0
    def restore():
        changes.rollback()
        run('sudo', 'systemctl', 'daemon-reload')
        if unit.exists():
            run('sudo', 'systemctl', 'enable' if enabled else 'disable', 'mcu-update-manager-web')
            run('sudo', 'systemctl', 'start' if active else 'stop', 'mcu-update-manager-web')
        run('sudo', 'nginx', '-t')
        run('sudo', 'systemctl', 'reload', 'nginx')
    try:
        run('sudo', 'nginx', '-t')
        if unit.exists():
            run('sudo', 'systemctl', 'disable', '--now', 'mcu-update-manager-web')
            changes.remove(unit, privileged=True)
        for path, content in site_updates.items():
            changes.write(path, content.encode(), 0o644, True)
        changes.remove(SNIPPET, privileged=True)
        navi = home / 'printer_data/config/.theme/navi.json'
        if navi.exists():
            changes.write(navi, navigation(navi.read_text(), remove=True).encode())
        services = home / 'printer_data/moonraker.asvc'
        if services.exists():
            changes.write(services, ('\n'.join(line for line in services.read_text().splitlines() if line.strip() != 'mcu-update-manager-web') + '\n').encode())
        changes.remove(receipt)
        run('sudo', 'systemctl', 'daemon-reload')
        run('sudo', 'nginx', '-t')
        run('sudo', 'systemctl', 'reload', 'nginx')
    except Exception:
        restore()
        raise
    return restore


def old_panel(root):
    class Entries(HTMLParser):
        names = None
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            value = attrs.get('src') if tag == 'script' else attrs.get('href') if tag == 'link' and attrs.get('rel') == 'modulepreload' else None
            if value and re.fullmatch(r'/?(?:\./)?assets/[A-Za-z0-9_./-]+\.js', value):
                self.names.append(value)
    entries = Entries()
    entries.names = []
    entries.feed((root / 'index.html').read_text())
    pending = [root / name.lstrip('/').removeprefix('./') for name in entries.names]
    seen, total = set(), 0
    while pending:
        path = contained_path(root, pending.pop())
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        total += path.stat().st_size
        if len(seen) > 10000 or total > 160 * 1024 * 1024:
            raise ValueError('Unexpected frontend module graph size.')
        source = path.read_text(encoding='utf-8')
        if 'mcu-update-manager-list' in source:
            return True
        # Supported Vite bundles contain literal imports and dependency-map names.
        # Follow their module graph, not stale/unreferenced assets from older builds.
        for name in re.findall(r'[\"\']([A-Za-z0-9_./-]+\.js)[\"\']', source):
            target = root / name.lstrip('/') if name.startswith(('/', 'assets/')) else path.parent / name
            pending.append(target)
    return False


def stage_original_ui(name, root, temporary):
    version, repository, digest = OFFICIAL[name]
    if (root / '.version').read_text().strip() != version:
        raise ValueError(f'Automatic old-panel removal supports {name} {version}; another frontend revision needs review.')
    archive = temporary / (name + '.zip')
    with urlopen(f'https://github.com/{repository}/releases/download/{version}/{name}.zip', timeout=60) as response:
        with archive.open('wb') as output:
            shutil.copyfileobj(response, output, length=1024 * 1024)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise ValueError('Official frontend archive checksum mismatch.')
    stage = temporary / name
    stage.mkdir()
    extract_official_ui(archive, stage)
    return stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--nginx-site', action='append', type=Path, help='One reviewed single-server nginx site; repeat for Fluidd.')
    parser.add_argument('--replace-embedded', action='store_true', help='Back up and replace a detected old patched UI with the same official version.')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if os.name != 'posix' or os.geteuid() == 0:
        raise ValueError('Run on the printer as your normal user, not root.')
    os.umask(0o077)
    home = Path.home()
    static = REPO / 'ui'
    distribution_files(static)
    if REPO != home / 'mcu-update-manager':
        raise ValueError('The maintained checkout must be ~/mcu-update-manager.')
    origin = run('git', '-C', REPO, 'remote', 'get-url', 'origin', capture_output=True, text=True).stdout.strip()
    branch = run('git', '-C', REPO, 'symbolic-ref', '--short', 'HEAD', capture_output=True, text=True).stdout.strip()
    dirty = run('git', '-C', REPO, 'status', '--porcelain', '--untracked-files=no', capture_output=True, text=True).stdout
    if origin != ORIGIN or branch != 'main' or dirty:
        raise ValueError('A clean official Git checkout on main is required; local changes were not overwritten.')
    idle()
    configuration = request('/server/config')['config']
    component = configuration.get('mcu_update_manager')
    if not isinstance(component, dict) or Path(component.get('repo_path', '')).expanduser().resolve() != REPO:
        raise ValueError('Install the matching backend first; the active MCU component does not belong to this checkout.')
    report_cartographer()
    conf = home / 'printer_data/config/moonraker.conf'
    original_conf = conf.read_bytes()
    new_conf = updater(original_conf.decode(), REPO)
    # Do not duplicate registrations hidden in another included configuration.
    main_headers = {line.strip().lower() for line in conf.read_text().splitlines() if line.strip().startswith('[')}
    for key in ('update_manager mcu-update-manager', 'update_manager mcu_update_manager', 'update_manager mcu-update-manager-web'):
        if key in configuration and '[' + key + ']' not in main_headers:
            raise ValueError(f'{key} is defined in another included file; consolidate it before installation.')
    navi = home / 'printer_data/config/.theme/navi.json'
    if navi.is_symlink() or navi.parent.is_symlink():
        raise ValueError('Navigation must not be an aliased file/directory.')
    original_navi = navi.read_bytes() if navi.exists() else None
    new_navi = navigation(original_navi.decode() if original_navi is not None else '')
    sites = args.nginx_site or [Path('/etc/nginx/sites-available') / name for name in ('mainsail', 'fluidd')
                                 if (Path('/etc/nginx/sites-enabled') / name).exists()]
    if not sites:
        raise ValueError('No enabled Mainsail/Fluidd nginx site found; use --nginx-site explicitly.')
    site_updates = {}
    for site in sites:
        site = site.resolve()
        if site.parent != Path('/etc/nginx/sites-available'):
            raise ValueError('Only root-controlled /etc/nginx/sites-available files are supported.')
        safe_root_file(site)
        site_updates[site] = nginx_site(site.read_text())
    safe_root_file(SNIPPET)
    if Path(SNIPPET).exists() and not Path(SNIPPET).read_text().startswith('# Managed by mcu-update-manager standalone\n'):
        raise ValueError('An unowned nginx snippet already exists.')
    legacy = [(name, home / name) for name in OFFICIAL if (home / name / 'index.html').is_file() and old_panel(home / name)]
    if legacy and not args.replace_embedded:
        raise ValueError('Old embedded panel detected. Re-run with --replace-embedded to back it up and remove it from Machine/Settings.')
    for _, root in legacy:
        proof = verify_embedded_ownership(root, home / 'printer_data/config/mcu-update-manager/ui-installation.json',
                                         REPO / 'frontend/legacy/known-builds')
        print('Verified embedded UI:', root, proof)
    unit = Path('/etc/systemd/system/mcu-update-manager-worker.service')
    expected_worker = f'ExecStart={home}/moonraker-env/bin/python -m mcu_update_manager.worker --journal {REPO}/cache/operation.json\n'
    if not unit.is_file() or '# Managed by mcu-update-manager' not in unit.read_text() or f'WorkingDirectory={REPO}\n' not in unit.read_text() or expected_worker not in unit.read_text():
        raise ValueError('The matching owned worker service is required. Existing service was not replaced.')
    if not project_alias('/etc/systemd/system/mcu-update-manager.service', unit):
        raise ValueError('The project service alias is missing; rerun the complete installer.')
    worker_content = unit_dependency(unit.read_text(), 'Unit', 'Wants', 'mcu-update-manager-web.service')
    user = run('id', '-un', capture_output=True, text=True).stdout.strip()
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_-]*', user):
        raise ValueError('Unsupported service user.')
    web_unit = Path('/etc/systemd/system/mcu-update-manager-web.service')
    safe_root_file(web_unit)
    web_content = (f'# Managed by mcu-update-manager standalone\n[Unit]\nDescription=mcu-update-manager static web UI\n'
                   f'After=network.target\nPartOf=mcu-update-manager-worker.service\n\n[Service]\nType=simple\nUser={user}\nWorkingDirectory={REPO}\n'
                   f'ExecStart={home}/moonraker-env/bin/python -m mcu_update_manager.web_server --root {static} --port 7143\n'
                   'Restart=on-failure\nRestartSec=3\nNoNewPrivileges=true\nPrivateTmp=true\nProtectSystem=strict\n'
                   'ProtectHome=read-only\n\n[Install]\nWantedBy=multi-user.target\n')
    old_web_content = web_content.replace('PartOf=mcu-update-manager-worker.service\n', '')
    if web_unit.exists() and web_unit.read_text() not in {web_content, old_web_content}:
        raise ValueError('An edited or unowned web service exists; nothing was overwritten.')
    if not web_unit.exists():
        try:
            with socket.create_connection(('127.0.0.1', 7143), timeout=1):
                raise ValueError('Loopback port 7143 is already used by another service.')
        except (ConnectionRefusedError, TimeoutError):
            pass
    services = home / 'printer_data/moonraker.asvc'
    service_lines = services.read_text().splitlines() if services.exists() else []
    if 'mcu-update-manager-web' not in service_lines:
        service_lines.append('mcu-update-manager-web')
    watched = {path: path.read_bytes() if path.exists() else None
               for path in [*site_updates, Path(SNIPPET), web_unit, services, unit]}
    watched.update({conf: original_conf, navi: original_navi})
    print('Plan: standalone sidebar entry; one Git updater for backend, profiles and bundled UI.')
    print('Old embedded frontends to back up and restore to official:', ', '.join(name for name, _ in legacy) or 'none')
    if args.dry_run:
        print('Dry run. No files or services changed.')
        return
    run('sudo', '-v')
    run('sudo', 'nginx', '-t')
    # Serve as the normal user on loopback. Git updates under umask 077 remain readable
    # without changing permissions on the user's home, checkout or private configuration.
    backup = home / 'mcu-update-manager-backups' / ('standalone-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    backup.mkdir(parents=True)
    print('Backup:', backup)
    changes = Changes(backup)
    web_existed = web_unit.exists()
    web_was_active = subprocess.run(['systemctl', 'is-active', '--quiet', 'mcu-update-manager-web'], check=False).returncode == 0
    web_was_enabled = subprocess.run(['systemctl', 'is-enabled', '--quiet', 'mcu-update-manager-web'], check=False).returncode == 0
    worker_was_active = subprocess.run(['systemctl', 'is-active', '--quiet', 'mcu-update-manager-worker'], check=False).returncode == 0
    with tempfile.TemporaryDirectory() as temporary:
        stages = [(name, root, stage_original_ui(name, root, Path(temporary))) for name, root in legacy]
        for name, root, _ in stages:
            if root.is_symlink():
                raise ValueError('Frontend root must not be a symlink.')
            with tarfile.open(backup / (name + '-embedded.tar.gz'), 'w:gz') as archive:
                archive.add(root, arcname=name)
        idle()
        for path, expected in watched.items():
            if path.is_symlink() or (path.read_bytes() if path.exists() else None) != expected:
                raise ValueError(f'Installation input changed during checks: {path}. No staged changes were applied.')
        try:
            changes.write(conf, new_conf.encode())
            changes.write(services, ('\n'.join(service_lines) + '\n').encode())
            changes.write(web_unit, web_content.encode(), 0o644, True)
            changes.write(unit, worker_content.encode(), 0o644, True)
            run('sudo', 'systemctl', 'daemon-reload')
            run('sudo', 'systemctl', 'enable', '--now', 'mcu-update-manager-web')
            run('sudo', 'systemctl', 'restart', 'mcu-update-manager-web')
            for attempt in range(20):
                try:
                    with urlopen('http://127.0.0.1:7143/', timeout=2) as response:
                        if response.status == 200 and b'MCU Update Manager' in response.read(4096):
                            break
                except Exception:
                    pass
                time.sleep(0.5)
            else:
                raise ValueError('The standalone UI service did not become ready.')
            run('systemctl', 'is-active', '--quiet', 'mcu-update-manager-web')
            for name, root, stage in stages:
                # Assets first, entry point last; config.json remains untouched.
                for source in sorted(stage.rglob('*'), key=lambda path: path.name == 'index.html'):
                    if source.is_file():
                        target = contained_path(root, root / source.relative_to(stage))
                        for parent in target.parents:
                            if parent == root:
                                break
                            parent.mkdir(exist_ok=True, parents=True)
                            parent.chmod(0o755)
                        changes.write(target, source.read_bytes(), 0o644)
                root.chmod(0o755)
            legacy_receipt = home / 'printer_data/config/mcu-update-manager/ui-installation.json'
            if legacy_receipt.is_file():
                receipt_data = json.loads(legacy_receipt.read_text())
                if receipt_data.get('schema') == 1 and receipt_data.get('root') in {str((home / name).resolve()) for name in OFFICIAL}:
                    changes.remove(legacy_receipt)
                else:
                    raise ValueError('Legacy UI receipt belongs to a custom location; review before migration.')
            changes.write(SNIPPET, snippet(static).encode(), 0o644, True)
            for site, content in site_updates.items():
                changes.write(site, content.encode(), 0o644, True)
            run('sudo', 'nginx', '-t')
            changes.write(navi, new_navi.encode())
            idle()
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
                raise ValueError('Matching Moonraker backend/worker did not become ready.')
            active = request('/server/config')['config']
            registration = active.get('update_manager mcu-update-manager', {})
            if registration.get('origin') != ORIGIN or Path(registration.get('path', '')).expanduser().resolve() != REPO:
                raise ValueError('Moonraker did not load the project updater.')
            if registration.get('managed_services') != ['moonraker', 'mcu-update-manager']:
                raise ValueError('Moonraker did not accept the project managed-service list.')
            run('systemctl', 'is-active', '--quiet', 'mcu-update-manager')
            inventory = request('/machine/mcu-update-manager/status?configured_only=true')
            if not isinstance(inventory.get('devices'), list) or not isinstance(inventory.get('profile_catalog'), list):
                raise ValueError('MCU device/profile catalogue could not be loaded.')
            idle()
            run('sudo', 'systemctl', 'reload', 'nginx')
            run('systemctl', 'is-active', '--quiet', 'mcu-update-manager-web')
            receipt = home / 'printer_data/config/mcu-update-manager/standalone-installation.json'
            changes.write(receipt, json.dumps({'schema': 1, 'root': str(static),
                'sites': list(map(str, site_updates)), 'backup': str(backup)}, indent=2).encode())
        except Exception:
            print('Installation failed; restoring changed configuration/UI files.', file=sys.stderr)
            run('sudo', 'systemctl', 'stop', 'mcu-update-manager-web')
            if not web_existed:
                run('sudo', 'systemctl', 'disable', 'mcu-update-manager-web')
            changes.rollback()
            run('sudo', 'systemctl', 'daemon-reload')
            if web_existed:
                run('sudo', 'systemctl', 'enable' if web_was_enabled else 'disable', 'mcu-update-manager-web')
                run('sudo', 'systemctl', 'start' if web_was_active else 'stop', 'mcu-update-manager-web')
            if not worker_was_active:
                run('sudo', 'systemctl', 'stop', 'mcu-update-manager-worker')
            run('sudo', 'nginx', '-t')
            run('sudo', 'systemctl', 'restart', 'moonraker')
            run('sudo', 'systemctl', 'reload', 'nginx')
            raise
    print('Installed. Refresh Mainsail with Ctrl+F5: sidebar > MCU Update Manager.')
    print('Fluidd: open ' + URL + ' on the same host/port; stock Fluidd has no navi.json sidebar hook.')
    print('Update Manager: mcu-update-manager (one update for backend, hardware profiles and GUI).')
    print('No firmware was flashed. Klipper was not restarted. Legacy UI backups:', backup)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('Installation stopped: ' + str(error), file=sys.stderr)
        sys.exit(1)
