import json
from pathlib import Path
from unittest.mock import patch

import pytest

from mcu_update_manager.devices import load_devices, dump_devices_yaml, validate_devices
from mcu_update_manager.path_safety import device_directory, vendor_firmware_path
from mcu_update_manager.status import latest_operation_for_device, reconcile_last_operation
from mcu_update_manager.verify_device import runtime_checks
from mcu_update_manager.moonraker_component import operation_result_status
from mcu_update_manager.prepare_build import generate_klipper_dot_config
from mcu_update_manager.firmware_source import redact_remote_url
from mcu_update_manager.flash_firmware import service_was_active
from mcu_update_manager.flash_firmware import split_command
from mcu_update_manager.flash_firmware import flash_firmware
from mcu_update_manager.flash_plan import flash_commands
from mcu_update_manager.manifest_safety import validate_manifest
from mcu_update_manager.installer import install_katapult
import hashlib
import ast
from mcu_update_manager.moonraker_component import MCUUpdateManagerComponent
from types import SimpleNamespace
import asyncio
from mcu_update_manager.confirmed_plans import ConfirmedPlans
from mcu_update_manager.instance_safety import verify_instance
from concurrent.futures import ThreadPoolExecutor
from mcu_update_manager.devices import confirm_device


@pytest.mark.parametrize("value", ["../escape", "..", ".", "/etc", "C:\\escape", "*", "a/b", ""])
def test_invalid_device_path_is_rejected(tmp_path, value):
    with pytest.raises(ValueError):
        device_directory(tmp_path, value)


@pytest.mark.parametrize("value", ["../../secret.bin", "/etc/passwd", "a\\..\\secret"])
def test_vendor_path_is_contained(tmp_path, value):
    with pytest.raises(ValueError):
        vendor_firmware_path(tmp_path, value)


def test_log_outside_device_workspace_is_never_read(tmp_path):
    directory = tmp_path / "mcu" / "current"
    directory.mkdir(parents=True)
    secret = tmp_path / "secret"
    secret.write_text("PRIVATE")
    (directory / "flash-result.json").write_text(json.dumps({"status": "ok", "log": str(secret)}))
    with patch("mcu_update_manager.status.read_log_tail") as read:
        result = latest_operation_for_device(device_id="mcu", build_root=str(tmp_path))
    read.assert_not_called()
    assert result["log"] is None


def test_matching_version_does_not_clear_failure():
    failed = {"status": "failed", "error": "canbus_query.py", "steps": []}
    assert reconcile_last_operation(failed, {"already_matching": True}) == failed


def test_runtime_chip_alone_is_not_connection_evidence():
    checks = runtime_checks({"detected_chip": "stm32h723xx"}, None)
    assert not checks["runtime_seen"]
    assert not checks["runtime_app_supported"]


@pytest.mark.parametrize("payload", [{}, {"status": "planned"}, {"flash": {"status": "unknown"}}])
def test_unknown_operation_fails_closed(payload):
    assert operation_result_status(payload) == "failed"


def test_mapping_empty_types_and_escaping(tmp_path):
    path = tmp_path / "devices.yaml"
    path.touch()
    assert load_devices(path) == {"devices": []}
    data = {"devices": [{"id": "mcu", "serial": "usb:# name\nnext: true", "confirmed_by_user": True}]}
    path.write_text(dump_devices_yaml(data))
    assert load_devices(path) == data
    with pytest.raises(ValueError):
        validate_devices({"devices": [{"id": "mcu", "confirmed_by_user": "false"}]})
    with pytest.raises(ValueError):
        validate_devices({"devices": [{"id": "mcu"}, {"id": "mcu"}]})


@pytest.mark.parametrize("extra", [{"kconfig_overrides": ["$(shell touch /tmp/pwn)"]},
                                  {"kconfig_overrides": ['CONFIG_CROSS_PREFIX="sh /home/pi/uploaded "']},
                                  {"gpio_pins_on_startup": 'PA1"\n$(shell echo bad)'}])
def test_make_injection_rejected_before_config_is_written(extra):
    build = {"architecture": "stm32", "processor": "STM32H723", "clock_reference": "25MHz crystal",
             "bootloader_offset": "128KiB", "communication": "usb", "usb_pins": "PA11/PA12", **extra}
    with pytest.raises(ValueError):
        generate_klipper_dot_config(build)


def test_credentials_and_query_parameters_are_redacted():
    assert redact_remote_url('https://user:secret@example.com/repo.git?token=other#secret') == 'https://example.com/repo.git'
    assert redact_remote_url('git@github.com:owner/repo.git') == 'git@github.com:owner/repo.git'


@pytest.mark.parametrize('code,text,expected', [(0, 'active', True), (3, 'inactive', False)])
def test_service_state_is_recorded(code, text, expected):
    with patch('mcu_update_manager.flash_firmware.subprocess.run', return_value=SimpleNamespace(returncode=code, stdout=text)):
        assert service_was_active() is expected


def test_unknown_service_state_blocks_before_flash():
    with patch('mcu_update_manager.flash_firmware.subprocess.run', return_value=SimpleNamespace(returncode=3, stdout='activating')):
        with pytest.raises(RuntimeError):
            service_was_active()


def test_protocol_mismatch_never_calls_mutation():
    component = MCUUpdateManagerComponent.__new__(MCUUpdateManagerComponent)
    component.server = SimpleNamespace(error=RuntimeError)
    called = []
    async def mutate(request):
        called.append(request)
        return {'status': 'ok'}
    handler = component._write_handler(mutate)
    with pytest.raises(RuntimeError, match='protocol mismatch'):
        asyncio.run(handler(SimpleNamespace(get_int=lambda key, default: 0)))
    assert not called
    assert asyncio.run(handler(SimpleNamespace(get_int=lambda key, default: 2)))['status'] == 'ok'


def test_concurrent_confirmations_preserve_both_mappings(tmp_path):
    discovery = tmp_path / 'discovery.json'
    discovery.write_text(json.dumps({'devices': [
        {'id': name, 'transport': 'can', 'can_interface': 'can0', 'canbus_uuid': uuid}
        for name, uuid in [('one', '123456789abc'), ('two', 'abcdef123456')]]}))
    mapping = tmp_path / 'devices.yaml'
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda name: confirm_device(mapping, discovery, name, 'profile'), ['one', 'two']))
    assert {row['id'] for row in load_devices(mapping)['devices']} == {'one', 'two'}


def test_installer_does_not_run_existing_aldis_binary_as_root():
    source = (Path(__file__).parents[1] / 'scripts/install.sh').read_text()
    assert 'sudo "$ALDIS_BIN"' not in source
    assert 'cp -- "$1" "$root_tmp/release.tar.xz"' in source
    assert '"$root_tmp/release.tar.xz" | sha256sum -c -' in source


def test_flash_approval_is_single_use_and_bound_to_target_and_artifact():
    plans = ConfirmedPlans()
    snapshot = {'device': 'mcu', 'sha256': 'first', 'profile': 'board'}
    token = plans.issue(snapshot)
    with pytest.raises(ValueError):
        plans.consume(token, {**snapshot, 'sha256': 'changed'})
    with pytest.raises(ValueError):
        plans.consume(token, snapshot)
    token = plans.issue(snapshot)
    plans.consume(token, snapshot)
    with pytest.raises(ValueError):
        plans.consume(token, snapshot)


def test_expired_flash_approval_requires_review_again():
    plans = ConfirmedPlans()
    with patch('mcu_update_manager.confirmed_plans.time.monotonic', return_value=0):
        token = plans.issue({'device': 'mcu'})
    with patch('mcu_update_manager.confirmed_plans.time.monotonic', return_value=121):
        with pytest.raises(ValueError):
            plans.consume(token, {'device': 'mcu'})


def test_service_and_running_source_must_belong_to_same_printer(tmp_path):
    config = tmp_path / 'printer.cfg'
    source = tmp_path / 'klipper'
    info = {'klipper_path': str(source), 'config_file': str(config), 'process_id': 123, 'software_version': 'v1.0.0'}
    def run(command, **kwargs):
        return SimpleNamespace(returncode=0, stdout='123\n' if command[0] == 'systemctl' else 'a' * 40 + '\n')
    with patch('mcu_update_manager.instance_safety.moonraker_info', return_value=info), \
         patch('mcu_update_manager.instance_safety.subprocess.run', side_effect=run):
        assert verify_instance('http://127.0.0.1:7125', config, [source])['commit'] == 'a' * 40
        with pytest.raises(ValueError, match='configuration'):
            verify_instance('http://127.0.0.1:7125', tmp_path / 'another.cfg', [source])
    with patch('mcu_update_manager.instance_safety.moonraker_info', return_value=info), \
         patch('mcu_update_manager.instance_safety.subprocess.run', return_value=SimpleNamespace(returncode=0, stdout='456')):
        with pytest.raises(ValueError, match='process'):
            verify_instance('http://127.0.0.1:7125', config, [source])


def test_flash_plan_fingerprint_covers_image_and_rejects_external_files(tmp_path):
    component = MCUUpdateManagerComponent.__new__(MCUUpdateManagerComponent)
    component.repo_path = tmp_path
    component.devices_path = 'devices.yaml'
    component.build_root = 'builds'
    component.artifact_root = 'artifacts'
    component.klipper_path = str(tmp_path / 'klipper')
    component.kalico_path = str(tmp_path / 'missing-kalico')
    component.katapult_path = str(tmp_path / 'missing-katapult')
    component.cartographer_firmware_path = str(tmp_path / 'missing-cartographer')
    component.moonraker_url = 'http://127.0.0.1:7125'
    component.printer_cfg = str(tmp_path / 'printer.cfg')
    component._profile_paths = lambda: []
    Path(component.klipper_path).mkdir()
    binary = tmp_path / 'artifacts/image.bin'
    binary.parent.mkdir()
    binary.write_bytes(b'first')
    elf = binary.with_suffix('.elf')
    elf.write_bytes(b'elf')
    manifest = tmp_path / 'builds/mcu/current/artifact.json'
    manifest.parent.mkdir(parents=True)
    data = {'artifact': {'path': str(binary), 'elf_path': str(elf)}, 'firmware_source': {'path': component.klipper_path}}
    manifest.write_text(json.dumps(data))
    command = ['python', '-m', 'cli', 'flash-firmware', '--artifact-manifest', str(manifest)]
    with patch('mcu_update_manager.instance_safety.verify_instance', return_value={'commit': 'a' * 40}), \
         patch('mcu_update_manager.moonraker_component.subprocess.run', return_value=SimpleNamespace(returncode=0, stdout='a' * 40)):
        first = component._flash_plan_snapshot('flash', 'mcu', command)
        binary.write_bytes(b'changed')
        second = component._flash_plan_snapshot('flash', 'mcu', command)
        assert ConfirmedPlans.fingerprint(first) != ConfirmedPlans.fingerprint(second)
        data['artifact']['path'] = str(tmp_path / 'private')
        manifest.write_text(json.dumps(data))
        with pytest.raises(ValueError, match='escapes'):
            component._flash_plan_snapshot('flash', 'mcu', command)


def test_flasher_arguments_keep_paths_with_spaces_and_metacharacters_literal():
    tool = '/home/pi/a folder/flashtool.py'
    image = '/home/pi/images/my firmware;literal.bin'
    command = flash_commands(tool, 'can0', 'abcdef123456', image)[3]
    arguments = split_command(command)
    assert arguments[1] == tool
    assert arguments[arguments.index('-f') + 1] == image


def test_executing_cli_rejects_external_manifest_before_plan_or_output_writes(tmp_path):
    outside = tmp_path / 'outside.json'
    outside.write_text('{}')
    with patch('mcu_update_manager.flash_firmware.create_flash_plan') as plan:
        with pytest.raises(ValueError):
            flash_firmware('mcu', 'devices.yaml', 'discovery.json', [], None, artifact_manifest=outside,
                           execute=True, build_root=tmp_path / 'builds', artifact_root=tmp_path / 'artifacts')
    plan.assert_not_called()
    assert not (tmp_path / 'flash.log').exists()


def test_cli_manifest_requires_contained_matching_binary_and_elf(tmp_path):
    source = tmp_path / 'klipper'
    artifacts = tmp_path / 'artifacts'
    artifacts.mkdir()
    binary, elf = artifacts / 'firmware.bin', artifacts / 'firmware.elf'
    binary.write_bytes(b'firmware')
    elf.write_bytes(b'elf')
    manifest = tmp_path / 'builds/mcu/current/artifact.json'
    manifest.parent.mkdir(parents=True)
    data = {'device': {'id': 'mcu'}, 'profile': {'digest': 'profile'},
            'firmware_source': {'path': str(source)},
            'artifact': {'path': str(binary), 'sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
                         'elf_path': str(elf), 'elf_sha256': hashlib.sha256(elf.read_bytes()).hexdigest()}}
    manifest.write_text(json.dumps(data))
    validate_manifest(manifest, 'mcu', tmp_path / 'builds', artifacts, [source])
    binary.write_bytes(b'changed')
    with pytest.raises(ValueError, match='changed'):
        validate_manifest(manifest, 'mcu', tmp_path / 'builds', artifacts, [source])


def test_existing_empty_katapult_path_is_not_considered_installed(tmp_path):
    target = tmp_path / 'katapult'
    target.mkdir()
    with patch('mcu_update_manager.installer.subprocess.run') as run:
        assert install_katapult(str(target))['status'] == 'blocked'
    run.assert_not_called()
    assert target.is_dir()


def test_python39_syntax_and_deferred_union_annotations():
    root = Path(__file__).parents[1] / 'mcu_update_manager'
    for path in root.glob('*.py'):
        tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path), feature_version=(3, 9))
        deferred = any(isinstance(node, ast.ImportFrom) and node.module == '__future__'
                       and any(alias.name == 'annotations' for alias in node.names) for node in tree.body)
        annotations = []
        for node in ast.walk(tree):
            if isinstance(node, ast.AnnAssign):
                annotations.append(node.annotation)
            elif isinstance(node, ast.arg) and node.annotation is not None:
                annotations.append(node.annotation)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns is not None:
                annotations.append(node.returns)
        uses_union = any(isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr)
                         for annotation in annotations for node in ast.walk(annotation))
        assert deferred or not uses_union, f'{path.name} evaluates Python 3.10 union annotations on Python 3.9'
