from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import importlib.util
import json
import os
import subprocess
import tarfile

import pytest
from mcu_update_manager.ui_installation import record_ui_installation, prepare_ui_restore, restore_ui, make_ui_readable


def archive(path, files):
    with tarfile.open(path, 'w:gz') as output:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            member.mode = 0o644
            output.addfile(member, BytesIO(content))


def installation(home):
    root = home / 'mainsail'
    root.mkdir(parents=True)
    (root / 'assets').mkdir()
    (root / 'index.html').write_bytes(b'old index')
    (root / 'assets/old.js').write_bytes(b'old asset')
    (root / 'config.json').write_bytes(b'old user settings')
    backups = home / 'mcu-update-manager-backups'
    backups.mkdir()
    backup = backups / 'mainsail.tar.gz'
    archive(backup, {'mainsail/index.html': b'old index', 'mainsail/assets/old.js': b'old asset',
                     'mainsail/config.json': b'old user settings'})
    distribution = home / 'distribution.tar.gz'
    archive(distribution, {'./index.html': b'new index', './assets/new.js': b'new asset'})
    (root / 'index.html').write_bytes(b'new index')
    (root / 'assets/new.js').write_bytes(b'new asset')
    receipt = home / 'printer_data/config/mcu-update-manager/ui-installation.json'
    record_ui_installation(root, backup, distribution, receipt)
    return root, backups, receipt


def test_uninstall_restores_owned_ui_and_keeps_user_settings(tmp_path):
    root, backups, receipt = installation(tmp_path)
    (root / 'config.json').write_bytes(b'updated user settings')
    plan = prepare_ui_restore(receipt, root, backups)
    restore_ui(plan)
    assert (root / 'index.html').read_bytes() == b'old index'
    assert (root / 'assets/old.js').read_bytes() == b'old asset'
    assert not (root / 'assets/new.js').exists()
    assert (root / 'config.json').read_bytes() == b'updated user settings'
    if os.name == 'posix':
        assert (root / 'index.html').stat().st_mode & 0o777 == 0o644


def test_newer_or_user_modified_ui_is_never_overwritten(tmp_path):
    root, backups, receipt = installation(tmp_path)
    (root / 'index.html').write_bytes(b'later Mainsail version')
    with pytest.raises(ValueError, match='changed'):
        prepare_ui_restore(receipt, root, backups)
    assert (root / 'index.html').read_bytes() == b'later Mainsail version'


@pytest.mark.skipif(os.name != 'posix', reason='POSIX permission bits are not preserved on Windows')
def test_install_with_private_umask_publishes_only_static_ui(tmp_path):
    root = tmp_path / 'mainsail'
    (root / 'assets').mkdir(parents=True, mode=0o700)
    for file in (root / 'index.html', root / 'assets/app.js', root / 'config.json'):
        file.write_text('test')
        file.chmod(0o600)
    root.chmod(0o700)
    parent_mode = tmp_path.stat().st_mode
    make_ui_readable(root, ['index.html', 'assets/app.js'])
    assert root.stat().st_mode & 0o777 == 0o755
    assert (root / 'assets').stat().st_mode & 0o777 == 0o755
    assert (root / 'index.html').stat().st_mode & 0o777 == 0o644
    assert (root / 'assets/app.js').stat().st_mode & 0o777 == 0o644
    assert (root / 'config.json').stat().st_mode & 0o777 == 0o600
    assert tmp_path.stat().st_mode == parent_mode


def test_permission_repair_refuses_to_publish_configuration(tmp_path):
    (tmp_path / 'config.json').write_text('private')
    with pytest.raises(ValueError, match='config.json'):
        make_ui_readable(tmp_path, ['config.json'])


def test_ui_backup_escape_and_archive_traversal_are_rejected(tmp_path):
    root, backups, receipt = installation(tmp_path)
    data = json.loads(receipt.read_text())
    data['backup'] = str(tmp_path / 'outside.tar.gz')
    receipt.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='escapes'):
        prepare_ui_restore(receipt, root, backups)


def test_mid_restore_failure_restores_installed_ui(tmp_path):
    root, backups, receipt = installation(tmp_path)
    plan = prepare_ui_restore(receipt, root, backups)
    original_replace = os.replace
    count = 0
    def replace(source, target):
        nonlocal count
        count += 1
        if count == 2:
            raise OSError('simulated disk failure')
        return original_replace(source, target)
    with patch('mcu_update_manager.ui_installation.os.replace', side_effect=replace):
        with pytest.raises(OSError):
            restore_ui(plan)
    assert (root / 'index.html').read_bytes() == b'new index'
    assert (root / 'assets/new.js').read_bytes() == b'new asset'


def test_failed_uninstall_rolls_back_and_can_be_retried(tmp_path):
    home = tmp_path / 'home'
    root, backups, receipt = installation(home)
    conf = home / 'printer_data/config/moonraker.conf'
    original = ('[server]\nport: 7125\n[update_manager mcu-update-manager]\n'
                'origin: https://github.com/locki-cz/mcu-update-manager.git\n')
    conf.write_text(original)
    spec = importlib.util.spec_from_file_location('uninstall_transaction_test', Path(__file__).parents[1] / 'scripts/uninstall.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    failed = False
    def run(command, **kwargs):
        nonlocal failed
        if command == ['sudo', 'systemctl', 'restart', 'moonraker'] and not failed:
            failed = True
            raise subprocess.CalledProcessError(1, command)
        return SimpleNamespace(returncode=0, stdout='')
    argv = ['uninstall.py', '--execute', '--mainsail-dir', str(root)]
    with patch.object(Path, 'home', return_value=home), patch.object(module.os, 'umask'), \
         patch.object(module.sys, 'argv', argv), patch.object(module.subprocess, 'run', side_effect=run):
        with pytest.raises(RuntimeError, match='rollback attempted'):
            module.main()
        assert conf.read_text() == original
        assert (root / 'index.html').read_bytes() == b'new index'
        assert receipt.exists()
        module.main()
    assert '[update_manager mcu-update-manager]' not in conf.read_text()
    assert (root / 'index.html').read_bytes() == b'old index'
    assert not receipt.exists()
