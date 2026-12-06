import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from mcu_update_manager.io_utils import atomic_write_json
from mcu_update_manager.operation_cache import new_operation, read_operation
from mcu_update_manager.worker import SETTINGS, execute_job, heartbeat_path, worker_ready, worker_alive
from mcu_update_manager.moonraker_component import MCUUpdateManagerComponent
from mcu_update_manager.moonraker_component import _operation_lock_owned
from mcu_update_manager.shared_lock import OperationLockError


def test_invalid_worker_job_is_failed_without_execution(tmp_path):
    journal = tmp_path / 'operation.json'
    operation = new_operation('flash', 'mcu')
    asyncio.run(execute_job(operation, journal))
    assert read_operation(journal)['status'] == 'failed'


def test_worker_heartbeat_rejects_reused_pid_and_stale_status(tmp_path):
    journal = tmp_path / 'operation.json'
    atomic_write_json(heartbeat_path(journal), {'protocol': 2, 'pid': 123, 'updated': 100, 'start_ticks': 'first'})
    with patch('mcu_update_manager.worker.os.kill'), patch('mcu_update_manager.worker.time.time', return_value=101), \
         patch('mcu_update_manager.worker.process_start', return_value='first'):
        assert worker_ready(journal)
    with patch('mcu_update_manager.worker.os.kill'), patch('mcu_update_manager.worker.process_start', return_value='second'):
        assert not worker_alive(journal)
    with patch('mcu_update_manager.worker.time.time', return_value=120):
        assert not worker_ready(journal)


def test_moonraker_close_does_not_cancel_worker_job(tmp_path):
    journal = tmp_path / 'operation.json'
    operation = new_operation('build', 'mcu')
    operation['worker_settings'] = {key: str(tmp_path / key) for key in SETTINGS}
    operation['worker_settings']['cache_path'] = str(journal)
    operation['worker_command'] = ['fake-build']
    async def scenario():
        entered, finish = asyncio.Event(), asyncio.Event()
        async def running(self, operation, command):
            entered.set()
            await finish.wait()
            assert command == ['fake-build']
        api = MCUUpdateManagerComponent.__new__(MCUUpdateManagerComponent)
        api.active_task = None
        with patch.object(MCUUpdateManagerComponent, '_run_cached_operation', running):
            job = asyncio.create_task(execute_job(operation, journal))
            await entered.wait()
            await api.close()
            assert not job.cancelled() and not job.done()
            finish.set()
            await job
    asyncio.run(scenario())


def test_recovery_acknowledgement_cancels_instead_of_replaying(tmp_path):
    journal = tmp_path / 'operation.json'
    operation = new_operation('flash', 'mcu')
    operation['status'] = 'interrupted'
    operation['worker_command'] = ['must-not-execute']
    atomic_write_json(journal, operation)
    component = MCUUpdateManagerComponent.__new__(MCUUpdateManagerComponent)
    component.cache_path = journal
    component.server = SimpleNamespace(error=RuntimeError)
    request = SimpleNamespace(get_str=lambda key: operation['job_id'], get_boolean=lambda key, default: True)
    assert asyncio.run(component._handle_acknowledge_recovery(request))['status'] == 'cancelled'
    saved = read_operation(journal)
    assert saved['status'] == 'cancelled'
    assert saved['recovery_acknowledged'] is True


def test_busy_flash_serves_cached_inventory_without_starting_discovery(tmp_path):
    cache = tmp_path / 'cache/last-status.json'
    atomic_write_json(cache, {'devices': [{'id': 'mcu'}], 'discovery': {}})
    component = MCUUpdateManagerComponent.__new__(MCUUpdateManagerComponent)
    component.repo_path = tmp_path
    component.server = SimpleNamespace(error=RuntimeError)
    component._status_command = lambda: ['python', '-m', 'cli', 'status']
    component._run_json_unlocked = AsyncMock()
    request = SimpleNamespace(get_str=lambda key, default: default)
    with patch('mcu_update_manager.moonraker_component.aldis_operation_lock', side_effect=OperationLockError('busy')):
        result = asyncio.run(component._handle_status(request))
    assert result['devices'] == [{'id': 'mcu'}]
    assert result['discovery']['scan_deferred'] is True
    component._run_json_unlocked.assert_not_called()


def test_worker_owned_lock_is_not_acquired_again_for_legacy_discovery():
    component = MCUUpdateManagerComponent.__new__(MCUUpdateManagerComponent)
    component._run_json_unlocked = AsyncMock(return_value={'devices': []})
    token = _operation_lock_owned.set(True)
    try:
        with patch('mcu_update_manager.moonraker_component.aldis_operation_lock') as lock:
            assert asyncio.run(component._run_json(['python', '-m', 'cli', 'discover'])) == {'devices': []}
        lock.assert_not_called()
    finally:
        _operation_lock_owned.reset(token)
