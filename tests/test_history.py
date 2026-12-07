import json
from pathlib import Path
import tempfile
import unittest

from mcu_update_manager.history import collect_history, operation_event, record_aldis, record_operation


class HistoryTests(unittest.TestCase):
    def test_only_terminal_operations_are_recorded_without_executable_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = Path(directory) / 'operation.json'
            operation = {'job_id': 'a' * 32, 'action': 'flash', 'status': 'running',
                         'worker_command': ['secret'], 'history_context': {'before_version': 'v1'}}
            record_operation(journal, operation)
            self.assertEqual(collect_history(journal)['events'], [])
            operation['status'] = 'ok'
            record_operation(journal, operation)
            event = collect_history(journal)['events'][0]
            self.assertEqual(event['before_version'], 'v1')
            self.assertNotIn('secret', json.dumps(event))

    def test_invalid_operation_shapes_are_ignored(self):
        self.assertIsNone(operation_event([]))
        self.assertIsNone(operation_event({'job_id': '../escape', 'status': 'ok'}))
        event = operation_event({'job_id': 'b' * 32, 'status': 'failed', 'history_context': []})
        self.assertEqual(event['before_version'], '')

    def test_aldis_run_is_idempotent_and_does_not_invent_completion_time(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = Path(directory) / 'operation.json'
            status = {'run': {'run_id': '1794131100761', 'state': 'finished',
                             'messages': [{'mcu': 'ebb', 'message': 'updating from v1 to v2'}],
                             'result': {'outcome': 'success', 'mcus': [{'name': 'ebb', 'outcome': 'success'}]}}}
            record_aldis(journal, status)
            record_aldis(journal, status)
            events = collect_history(journal)['events']
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]['devices'][0]['target_version'], 'v2')
            self.assertEqual(events[0]['completed_at'], '')

    def test_malformed_agent_collections_do_not_break_history(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = Path(directory) / 'operation.json'
            journal.write_text('[]')
            record_aldis(journal, {'run': {'run_id': 'test', 'state': 'finished', 'messages': None,
                                         'result': {'outcome': 'failed', 'mcus': None}}})
            self.assertEqual(collect_history(journal)['events'][0]['status'], 'failed')
