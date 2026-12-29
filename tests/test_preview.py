"""Only fictional networks. No device, user configuration or network needed."""
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from wifi_migrate.errors import MigrationError
from wifi_migrate.formats import load
from wifi_migrate.pdf import export_pdf
from wifi_migrate.reports import write_report
from wifi_migrate.workflow import preview_run

try:
    import tkinter as tk
except ImportError:
    tk = None

SOURCE = Path(__file__).resolve().parents[1] / 'examples/synthetic-settings.xml'


class OfflinePreviewTests(unittest.TestCase):
    def test_report_retries_only_transient_locks(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/'progress.json'
            dest.write_bytes(b'old')
            locked = PermissionError('locked')
            locked.winerror = 32
            original = Path.replace
            def retry(src, target):
                if not getattr(retry, 'failed', False):
                    retry.failed = True
                    raise locked
                return original(src, target)
            with patch.object(Path, 'replace', retry), patch('wifi_migrate.reports.time.sleep') as wait:
                write_report(dest, {'count':1})
                wait.assert_called_once()
            self.assertIn('"count": 1', dest.read_text())
            before = dest.read_bytes()
            with patch.object(Path, 'replace', side_effect=locked), patch('wifi_migrate.reports.time.sleep') as wait:
                with self.assertRaises(MigrationError):
                    write_report(dest, {})
                self.assertEqual(wait.call_count,4)
            self.assertEqual(dest.read_bytes(),before)
            self.assertEqual(list(Path(tmp).iterdir()),[dest])

    def test_preview_never_creates_output(self):
        with patch('wifi_migrate.workflow.export_run') as export:
            records, folder, summary = preview_run(SOURCE)
        export.assert_not_called()
        self.assertIsNone(folder)
        self.assertTrue(summary['preview'])
        self.assertEqual(len(records), 8)
        self.assertEqual(summary['qr_ready'], 5)
        self.assertNotIn('password', summary)

    def test_preview_pdf_only_writes_selected_pdf(self):
        try:
            import reportlab
        except ImportError:
            self.skipTest('PDF dependencies not installed')
        records, _, _ = preview_run(SOURCE)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/'sample.pdf'
            selected = {r['id'] for r in records if r['security_types'] == [2, 4]}
            report = export_pdf(None, dest, selected, preview=records)
            self.assertEqual(report['qr_count'], len(selected))
            self.assertTrue(dest.read_bytes().startswith(b'%PDF'))
            self.assertEqual(list(Path(tmp).iterdir()), [dest])

    def test_read_errors_name_the_position_without_echoing_private_fields(self):
        cases = [('sample.csv', 'SSID,Password\nprivate,secret,extra\n', '第 2 行'),
                 ('sample.csv', 'SSID,SSID\nprivate,secret\n', '列名'),
                 ('sample.json', '[\n{"ssid":"private" "password":"secret"}]', '第 2 行'),
                 ('sample.xml', '<WLANProfile><name>private</WLANProfile>', '第 1 行')]
        with tempfile.TemporaryDirectory() as tmp:
            for name, contents, fragment in cases:
                with self.subTest(name=name, fragment=fragment):
                    path = Path(tmp)/name
                    path.write_text(contents, encoding='utf-8')
                    with self.assertRaisesRegex(MigrationError, fragment) as error:
                        load(path)
                    self.assertNotIn('private', str(error.exception))
                    self.assertNotIn('secret', str(error.exception))


@unittest.skipIf(tk is None, 'Tk unavailable')
class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        from wifi_migrate.gui import Workbench
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('Tk display unavailable')
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        with patch('wifi_migrate.gui.discover',return_value=None):
            self.app = Workbench(self.root)

    def wait(self):
        deadline = time.monotonic() + 5
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(.005)
        self.assertFalse(self.app.busy)
        self.assertIsNone(self.app.poll_id)

    def test_preview_merge_subset_restore_clear(self):
        app = self.app
        with patch('wifi_migrate.gui.export_run') as export, patch('wifi_migrate.gui.new_run') as new:
            app.read(SOURCE, preview=True)
            self.wait()
            self.assertTrue(app.export_all_button.instate(['!disabled']))
            self.assertTrue(all(b.instate(['disabled']) for b in app.result_controls))
            with patch('wifi_migrate.gui.filedialog.askopenfilename',return_value=str(SOURCE)):
                app.merge_file()
                self.wait()
            self.assertEqual(len(app.records), 16)
            self.assertIsNone(app.run_path)
            export.assert_not_called()
            new.assert_not_called()
        app.use_subset(app.records[:1], Path('example'), {'records':1,'qr_written':1,'app_records':1})
        self.assertTrue(app.restore_button.instate(['!disabled']))
        app.restore_full()
        self.assertTrue(app.run_summary['preview'])
        self.assertIsNone(app.run_path)
        self.assertEqual(len(app.records),16)
        app.clear_result()
        self.assertIsNone(app.records)
        self.assertFalse(app.run_summary)
        self.assertIsNone(app.full_result)

    def test_export_preview_requires_confirmation_and_uses_memory(self):
        app = self.app
        app.read_done(preview_run(SOURCE))
        with tempfile.TemporaryDirectory() as tmp, patch('wifi_migrate.gui.load') as read:
            folder = Path(tmp)/'export'
            with patch('wifi_migrate.gui.new_run',return_value=folder), \
                    patch('wifi_migrate.gui.messagebox.askyesno',side_effect=[False,True]):
                app.export_preview()
                self.assertFalse(app.busy)
                self.assertFalse(folder.exists())
                app.export_preview()
                self.wait()
            read.assert_not_called()
            self.assertEqual(app.run_path,folder)
            self.assertTrue((folder/'review.html').exists())
            self.assertTrue(app.export_all_button.instate(['disabled']))

    def test_download_backlog_cannot_delay_completion(self):
        app = self.app
        self.assertIsNone(app.poll_id)
        app.busy = True
        done = Mock()
        for i in range(512):
            app.events.put(('progress',(i,512),None))
        app.events.put(('done','result',done))
        app.poll()
        done.assert_called_once_with('result')
        self.assertTrue(app.events.empty())
        self.assertIsNone(app.poll_id)
        self.assertFalse(app.busy)

    def test_tasks_can_chain_without_permanent_polling(self):
        done = Mock()
        self.app.task('first', lambda:1, lambda n:self.app.task('second',lambda:n+1,done))
        self.wait()
        done.assert_called_once_with(2)
        self.assertIsNone(self.app.poll_id)

    def test_same_device_invalidates_the_trial_even_after_clearing_source(self):
        app = self.app
        app.device_ids['target'].set('example')
        app.ready_to_save = app.trial_visible = True
        app.device_ids['source'].set('example')
        app.device_ids['source'].set('')
        self.assertFalse(app.trial_visible)
        self.assertFalse(app.ready_to_save)
