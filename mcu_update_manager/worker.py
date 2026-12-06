"""Systemd-supervised operation executor, independent of Moonraker's lifecycle."""

from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path
import signal
import threading
import time
from types import SimpleNamespace

from .confirmed_plans import ConfirmedPlans
from .io_utils import atomic_write_json
from .operation_cache import mark_interrupted, read_operation, finish_operation


SETTINGS = (
    'repo_path', 'cache_path', 'printer_cfg', 'serial_dir', 'devices_path',
    'can_interface', 'can_bitrate', 'katapult_path', 'klipper_path', 'kalico_path',
    'cartographer_firmware_path', 'profile_dirs', 'custom_profile_dir',
    'build_root', 'artifact_root', 'moonraker_url',
)


def heartbeat_path(journal):
    return Path(journal).with_name('worker.json')


def worker_ready(journal):
    heartbeat = read_operation(heartbeat_path(journal))
    if (not heartbeat or heartbeat.get('protocol') != 2 or not isinstance(heartbeat.get('updated'), (int, float))
            or not 0 <= time.time() - heartbeat['updated'] <= 10):
        return False
    return worker_alive(journal)


def process_start(pid):
    try:
        return (Path('/proc') / str(pid) / 'stat').read_text().rsplit(')', 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def worker_alive(journal):
    heartbeat = read_operation(heartbeat_path(journal))
    if not heartbeat or heartbeat.get('protocol') != 2:
        return False
    try:
        pid = heartbeat['pid']
        if not isinstance(pid, int) or pid <= 0:
            return False
        os.kill(pid, 0)
    except (OSError, KeyError, TypeError):
        return False
    return bool(heartbeat.get('start_ticks') and process_start(pid) == heartbeat['start_ticks'])


async def execute_job(operation, journal):
    from .moonraker_component import MCUUpdateManagerComponent
    settings = operation.get('worker_settings')
    command = operation.get('worker_command')
    if (not isinstance(settings, dict) or set(settings) != set(SETTINGS)
            or not isinstance(command, list) or not command or not all(isinstance(value, str) for value in command)):
        finish_operation(journal, operation, status='failed', error='Invalid worker job; no command was executed.')
        return
    component = MCUUpdateManagerComponent.__new__(MCUUpdateManagerComponent)
    for key in SETTINGS:
        value = settings[key]
        setattr(component, key, Path(value) if key in {'repo_path', 'cache_path', 'custom_profile_dir'} else value)
    if component.cache_path.resolve() != Path(journal).resolve():
        finish_operation(journal, operation, status='failed', error='Worker journal does not match the submitted instance.')
        return
    component.server = SimpleNamespace(error=RuntimeError)
    component.operation_lock = asyncio.Lock()
    component.confirmed_plans = ConfirmedPlans()
    await component._run_cached_operation(operation, command)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--journal', required=True)
    args = parser.parse_args()
    journal = Path(args.journal).expanduser().resolve()
    journal.parent.mkdir(parents=True, exist_ok=True)
    from .shared_lock import aldis_operation_lock
    with aldis_operation_lock(str(journal.with_name('worker.lock'))):
        serve(journal)


def serve(journal):
    stopping = threading.Event()
    finished = threading.Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stopping.set())
    current = read_operation(journal)
    if current and current.get('status') == 'running':
        mark_interrupted(journal)

    def heartbeat():
        while not finished.is_set():
            atomic_write_json(heartbeat_path(journal), {'protocol': 2, 'pid': os.getpid(), 'start_ticks': process_start(os.getpid()), 'updated': time.time()})
            finished.wait(2)

    thread = threading.Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        while not stopping.is_set():
            operation = read_operation(journal)
            if operation and operation.get('status') == 'queued':
                try:
                    asyncio.run(execute_job(operation, journal))
                except Exception as exc:
                    finish_operation(journal, operation, status='failed', error=str(exc))
            else:
                stopping.wait(0.5)
    finally:
        finished.set()
        thread.join(timeout=5)
        heartbeat_path(journal).unlink(missing_ok=True)


if __name__ == '__main__':
    main()
