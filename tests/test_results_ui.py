import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

try:
    import tkinter as tk
except ImportError:
    tk = None

from wifi_migrate.migration import record_event
from wifi_migrate.results_ui import confirm_result, sanitize_details, show_results


def _collect_widget_text(widget):
    chunks = []
    for option in ('text',):
        try:
            value = widget.cget(option)
            if value:
                chunks.append(str(value))
        except tk.TclError:
            pass
    if isinstance(widget, tk.Text):
        chunks.append(widget.get('1.0', 'end'))
    for child in widget.winfo_children():
        child_text = _collect_widget_text(child)
        if child_text:
            chunks.append(child_text)
    return '\n'.join(chunks)


class _FakeApp:
    def __init__(self, root, run_path=None, records=None, route='qr', target='SYNTHETIC-PHONE-01'):
        self.root = root
        self.run_path = Path(run_path) if run_path is not None else None
        self.records = list(records) if records is not None else []
        self.run_summary = {
            'records': len(self.records),
            'app_records': min(len(self.records), 2),
            'qr_written': len(self.records),
        }
        self.device_ids = {
            'source': tk.StringVar(root, value=''),
            'target': tk.StringVar(root, value=target),
        }
        self.busy = False
        self._route = route
        self.opened_paths = []
        self.logged = []
        self.results_opened = 0

    def current_route(self):
        return self._route

    def log_migration(self, route, state, evidence, **fields):
        self.logged.append((route, state, evidence, fields))
        return record_event(self.run_path, route, self.device_ids['target'].get(), state,
                            evidence=evidence, **fields)

    def show_results(self):
        self.results_opened += 1
        return show_results(self)

    def confirm_result(self):
        return confirm_result(self)

    def open_path(self, path):
        self.opened_paths.append(Path(path))


@unittest.skipIf(tk is None, 'Tk unavailable')
class ResultsUiTests(unittest.TestCase):
    def make_root(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest('Tk display unavailable: ' + type(error).__name__)
        root.withdraw()
        self.addCleanup(root.destroy)
        return root

    def synthetic_records(self, count=4):
        return [
            {
                'id': f'synthetic-{idx}',
                'ssid': f'SYNTHETIC-NET-{idx}',
                'password': f'SYNTHETIC-SECRET-{idx}',
                'security': ['WPA2-Personal'],
                'security_types': ['wpa2'],
            }
            for idx in range(1, count + 1)
        ]

    def test_sanitize_details_redacts_credential_fields_and_qr_payload(self):
        dirty = {
            'counts': {'SYSTEM_CONFIRMED': 2},
            'password': 'SYNTHETIC-TOP-SECRET',
            'nested': {
                'preSharedKey': 'SYNTHETIC-PSK',
                'qr_payload': 'WIFI:T:WPA;S:SYNTHETIC;P:SYNTHETIC-QR-PASS;;',
                'safe_note': 'WIFI:T:WPA;S:SYNTHETIC;P:SYNTHETIC-INLINE;;',
                'id': 'abc:1',
            },
        }
        cleaned = sanitize_details(dirty)
        serialized = json.dumps(cleaned, ensure_ascii=False)
        self.assertNotIn('SYNTHETIC-TOP-SECRET', serialized)
        self.assertNotIn('SYNTHETIC-PSK', serialized)
        self.assertNotIn('SYNTHETIC-QR-PASS', serialized)
        self.assertNotIn('SYNTHETIC-INLINE', serialized)
        self.assertEqual(cleaned['counts']['SYSTEM_CONFIRMED'], 2)
        self.assertEqual(cleaned['nested']['id'], 'abc:1')

    def test_confirm_result_records_verification_and_opens_report(self):
        root = self.make_root()
        with tempfile.TemporaryDirectory() as directory:
            app = _FakeApp(root, run_path=directory, records=self.synthetic_records(5), route='qr')
            dialog = confirm_result(app)
            self.assertIsNotNone(dialog)
            root.update_idletasks()
            placed_w, placed_h = dialog.placed_size
            self.assertLessEqual(dialog.winfo_reqwidth(), placed_w)
            self.assertLessEqual(dialog.winfo_reqheight(), placed_h)
            self.assertLessEqual(placed_w, 780)
            self.assertLessEqual(placed_h, 580)

            # Invalid count should stay open and show inline error.
            dialog.count_var.set('99')
            dialog.submit()
            self.assertTrue(dialog.winfo_exists())
            self.assertIn('1 到 5', dialog.error_var.get())
            self.assertEqual(app.logged, [])

            # Valid auto-reconnect verification should persist and open results.
            dialog.select_state('AUTO_RECONNECT_VERIFIED')
            dialog.count_var.set('3')
            dialog.submit()
            self.assertFalse(dialog.winfo_exists())
            self.assertEqual(len(app.logged), 1)
            route, state, evidence, fields = app.logged[0]
            self.assertEqual((route, state, evidence, fields), ('qr', 'AUTO_RECONNECT_VERIFIED', 'user_confirmed', {'count': 3}))
            self.assertEqual(app.results_opened, 1)
            self.assertIsNotNone(app._results_dialog)
            self.assertEqual(app._results_dialog.highest_stage, 4)

            text = _collect_widget_text(app._results_dialog)
            self.assertIn('已验证自动重连', text)
            self.assertIn('user_confirmed', text)
            self.assertNotIn('SYNTHETIC-SECRET-', text)

    def test_confirm_result_guards_empty_and_busy_and_zero_disk(self):
        root = self.make_root()
        empty_app = _FakeApp(root, run_path=None, records=[])
        with patch('wifi_migrate.results_ui.messagebox.showinfo') as info:
            self.assertIsNone(confirm_result(empty_app))
            info.assert_called_once()

        busy_app = _FakeApp(root, run_path=None, records=self.synthetic_records(2))
        busy_app.busy = True
        self.assertIsNone(confirm_result(busy_app))

        # When run_path is None and log_migration fails with TypeError, show inline error instead of crashing.
        no_disk_app = _FakeApp(root, run_path=None, records=self.synthetic_records(2))
        dialog = confirm_result(no_disk_app)
        self.assertIsNotNone(dialog)
        dialog.count_var.set('1')
        dialog.submit()
        self.assertTrue(dialog.winfo_exists())
        self.assertIn('本地运行目录', dialog.error_var.get())
        dialog.destroy()

    def test_show_results_distinguishes_all_four_stages_and_legacy_report(self):
        root = self.make_root()
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            app = _FakeApp(root, run_path=run_dir, records=self.synthetic_records(3))

            # Stage 0: exported locally, no phone events yet.
            dlg0 = show_results(app)
            self.assertEqual(dlg0.highest_stage, 0)
            self.assertIn('不代表手机已保存', _collect_widget_text(dlg0))
            dlg0.destroy()

            # Legacy helper report must stay stage 0 (unverified) with warning.
            record_event(
                run_dir, 'helper', 'SYNTHETIC-PHONE-01', 'UNKNOWN',
                evidence='legacy_helper_report_unverified',
                details={'report_version': 1, 'rows': [{'index': 1, 'reported_state': 'SYSTEM_CONFIRMED'}]},
            )
            dlg_legacy = show_results(app)
            self.assertEqual(dlg_legacy.highest_stage, 0)
            legacy_text = _collect_widget_text(dlg_legacy)
            self.assertIn('旧版助手', legacy_text)
            dlg_legacy.destroy()

            # Stage 1: passive transfer only.
            record_event(run_dir, 'qr', 'SYNTHETIC-PHONE-01', 'TRANSFERRED', evidence='adb_file_copy', count=3)
            dlg1 = show_results(app)
            self.assertEqual(dlg1.highest_stage, 1)
            dlg1.destroy()

            # Stage 2: submitted with details.
            record_event(
                run_dir, 'adb', 'SYNTHETIC-PHONE-01', 'SUBMITTED',
                evidence='adb_command_and_list_check',
                details={
                    'counts': {'processed': 2, 'saved_list_visible': 1, 'failed': 1},
                    'rows': [
                        {'id': 'synthetic-1', 'state': 'saved_list_visible'},
                        {'id': 'synthetic-2', 'state': 'failed'},
                    ],
                },
            )
            dlg2 = show_results(app)
            self.assertEqual(dlg2.highest_stage, 2)
            dlg2.destroy()

            # Stage 3: system list visible.
            record_event(run_dir, 'adb', 'SYNTHETIC-PHONE-01', 'SYSTEM_VISIBLE', evidence='user_confirmed', count=2)
            dlg3 = show_results(app)
            self.assertEqual(dlg3.highest_stage, 3)
            dlg3.destroy()

            # Stage 4: auto reconnect verified.
            record_event(run_dir, 'adb', 'SYNTHETIC-PHONE-01', 'AUTO_RECONNECT_VERIFIED', evidence='user_confirmed', count=2)
            dlg4 = show_results(app)
            self.assertEqual(dlg4.highest_stage, 4)
            root.update_idletasks()
            placed_w, placed_h = dlg4.placed_size
            self.assertLessEqual(dlg4.winfo_reqwidth(), placed_w)
            self.assertLessEqual(dlg4.winfo_reqheight(), placed_h)
            self.assertLessEqual(placed_w, 780)
            self.assertLessEqual(placed_h, 580)
            dlg4.destroy()

    def test_confirm_from_results_replaces_old_report_without_duplicates(self):
        root = self.make_root()
        with tempfile.TemporaryDirectory() as directory:
            app = _FakeApp(root, run_path=directory, records=self.synthetic_records(2), route='wpm')
            first_report = show_results(app)
            self.assertEqual(first_report.highest_stage, 0)
            first_report.confirm_button.invoke()
            confirm_dlg = app._confirm_dialog
            self.assertIsNotNone(confirm_dlg)
            confirm_dlg.count_var.set('2')
            confirm_dlg.submit()
            self.assertFalse(first_report.winfo_exists())
            self.assertIsNotNone(app._results_dialog)
            self.assertTrue(app._results_dialog.winfo_exists())
            self.assertEqual(app._results_dialog.highest_stage, 3)
            app._results_dialog.destroy()

    def test_show_results_expandable_details_and_no_plaintext_passwords(self):
        root = self.make_root()
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            record_event(
                run_dir, 'helper', 'SYNTHETIC-PHONE-02', 'SUBMITTED',
                evidence='imported_helper_report',
                details={
                    'report_version': 2,
                    'processed_count': 2,
                    'unprocessed_count': 1,
                    'cancelled_batches': 0,
                    'counts': {'SYSTEM_CONFIRMED': 2, 'NOT_STARTED': 1},
                    'password': 'SYNTHETIC-LEAK-PASSWORD',
                    'rows': [
                        {'index': 1, 'id': 'hash:1', 'batch': 1, 'state': 'SYSTEM_CONFIRMED'},
                        {'index': 2, 'id': 'hash:2', 'batch': 1, 'state': 'SYSTEM_CONFIRMED', 'psk': 'SYNTHETIC-ROW-PSK'},
                        {'index': 3, 'id': 'hash:3', 'batch': 0, 'state': 'NOT_STARTED'},
                    ],
                },
            )
            app = _FakeApp(root, run_path=run_dir, records=self.synthetic_records(3))
            dialog = show_results(app)
            self.assertEqual(len(dialog.detail_toggles), 1)
            toggle_btn, detail_box, text_widget, expanded = dialog.detail_toggles[0]
            self.assertFalse(expanded['open'])
            self.assertEqual(toggle_btn.cget('text'), '展开详情 ▸')

            # Expand and verify structured details + redaction.
            toggle_btn.invoke()
            self.assertTrue(expanded['open'])
            self.assertEqual(toggle_btn.cget('text'), '收起详情 ▾')
            detail_content = text_widget.get('1.0', 'end')
            self.assertIn('hash:1', detail_content)
            self.assertIn('系统确认', detail_content)
            self.assertIn('[已隐藏]', detail_content)
            self.assertNotIn('SYNTHETIC-LEAK-PASSWORD', detail_content)
            self.assertNotIn('SYNTHETIC-ROW-PSK', detail_content)

            full_text = _collect_widget_text(dialog)
            self.assertNotIn('SYNTHETIC-SECRET-', full_text)
            self.assertNotIn('SYNTHETIC-LEAK-PASSWORD', full_text)
            self.assertNotIn('SYNTHETIC-ROW-PSK', full_text)

            # Collapse again.
            toggle_btn.invoke()
            self.assertFalse(expanded['open'])
            self.assertEqual(toggle_btn.cget('text'), '展开详情 ▸')
            dialog.destroy()

    def test_show_results_handles_missing_run_path_and_corrupted_json(self):
        root = self.make_root()
        no_run_app = _FakeApp(root, run_path=None, records=self.synthetic_records(2))
        dlg = show_results(no_run_app)
        self.assertEqual(dlg.highest_stage, 0)
        self.assertTrue(dlg.folder_button.instate(['disabled']))
        dlg.destroy()

        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            (run_dir / 'migration-results.json').write_text('{not-json', encoding='utf-8')
            corrupt_app = _FakeApp(root, run_path=run_dir, records=self.synthetic_records(2))
            dlg2 = show_results(corrupt_app)
            self.assertIn('无法读取迁移报告文件', _collect_widget_text(dlg2))
            dlg2.destroy()


if __name__ == '__main__':
    unittest.main()
