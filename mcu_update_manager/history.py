"""Bounded, server-observed operation history. Never expose executable job payloads."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from .io_utils import atomic_write_json
from .path_safety import contained_path


def text(value, limit=2000):
    value = str(value or '')[:limit]
    return re.sub(r'(https?://)[^/\s@]+@', r'\1[redacted]@', value)


def history_root(journal):
    root = Path(journal).parent
    return contained_path(root, root / 'history')


def operation_event(operation):
    if not isinstance(operation, dict):
        return None
    identifier = operation.get('job_id', '')
    if not isinstance(identifier, str) or not re.fullmatch(r'[a-f0-9]{32}', identifier):
        return None
    if operation.get('status') not in {'ok', 'failed', 'blocked', 'interrupted', 'cancelled'}:
        return None
    context = operation.get('history_context')
    if not isinstance(context, dict):
        context = {}
    return {'id': identifier, 'source': 'manager', 'action': text(operation.get('action'), 80),
            'device_id': text(operation.get('device_id'), 128), 'status': operation['status'],
            'started_at': text(operation.get('started_at'), 80), 'completed_at': text(operation.get('completed_at'), 80),
            'error': text(operation.get('error')), 'before_version': text(context.get('before_version'), 200),
            'target_ref': text(context.get('target_ref'), 200), 'profile_id': text(context.get('profile_id'), 200)}


def save_event(journal, event):
    root = history_root(journal)
    target = contained_path(root, root / (event['id'] + '.json'))
    atomic_write_json(target, event)


def record_operation(journal, operation):
    event = operation_event(operation)
    if event:
        save_event(journal, event)


def record_aldis(journal, status):
    run = status.get('run') if isinstance(status, dict) else None
    if not isinstance(run, dict) or run.get('state') != 'finished' or not isinstance(run.get('result'), dict):
        return
    run_id = run.get('run_id')
    if not isinstance(run_id, str) or len(run_id) > 100:
        return
    result = run['result']
    if result.get('outcome') not in {'success', 'failed'}:
        return
    versions = {}
    messages = []
    raw_messages = run.get('messages')
    for item in (raw_messages if isinstance(raw_messages, list) else [])[-500:]:
        if not isinstance(item, dict):
            continue
        message = text(item.get('message'))
        messages.append({'device': text(item.get('mcu'), 128), 'message': message})
        match = re.fullmatch(r'updating from (\S+) to (\S+)', message)
        if match and item.get('mcu'):
            versions[str(item['mcu'])] = {'before_version': match[1], 'target_version': match[2]}
    devices = []
    raw_devices = result.get('mcus')
    for item in (raw_devices if isinstance(raw_devices, list) else [])[:100]:
        if isinstance(item, dict):
            name = text(item.get('name'), 128)
            devices.append({'name': name, 'status': text(item.get('outcome'), 40),
                            'message': text(item.get('message')), **versions.get(name, {})})
    # Aldis run IDs are Unix milliseconds. Never invent a completion timestamp.
    started = ''
    if run_id.isdigit() and 12 <= len(run_id) <= 14:
        try:
            started = datetime.fromtimestamp(int(run_id) / 1000, timezone.utc).isoformat()
        except (ValueError, OverflowError, OSError):
            pass
    save_event(journal, {'id': 'aldis-' + hashlib.sha256(run_id.encode()).hexdigest()[:32], 'source': 'aldis',
        'action': 'update_all' if len(devices) > 1 else 'update', 'device_id': devices[0]['name'] if len(devices) == 1 else '',
        'status': 'ok' if result['outcome'] == 'success' else 'failed', 'started_at': started, 'completed_at': '',
        'devices': devices, 'messages': messages, 'error': '' if result['outcome'] == 'success' else 'Aldis reported a failed update.'})


def collect_history(journal, limit=250):
    root = history_root(journal)
    events = {}
    if root.is_dir():
        for candidate in sorted(root.glob('*.json'), reverse=True)[:2000]:
            try:
                path = contained_path(root, candidate)
                if path.stat().st_size > 2 * 1024 * 1024:
                    continue
                event = json.loads(path.read_text())
                if isinstance(event, dict) and isinstance(event.get('id'), str):
                    events[event['id']] = event
            except (OSError, ValueError):
                continue
    try:
        event = operation_event(json.loads(Path(journal).read_text()))
        if event:
            events.setdefault(event['id'], event)
    except (OSError, ValueError):
        pass
    return {'events': sorted(events.values(), key=lambda event: text(event.get('completed_at') or event.get('started_at'), 80), reverse=True)[:limit],
            'scope': 'Recorded MCU Manager operations and observed finished Aldis runs. Earlier operations may not be available.'}
