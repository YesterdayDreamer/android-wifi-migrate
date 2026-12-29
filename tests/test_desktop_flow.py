"""Desktop acceptance tests using the shipped fictional sample only."""

import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import tkinter as tk
except ImportError:
    tk = None

SOURCE = Path(__file__).resolve().parents[1] / 'examples/synthetic-settings.xml'


@unittest.skipIf(tk is None, 'No Tk')
class DesktopFlow(unittest.TestCase):
    def setUp(self):
        from wifi_migrate.gui import Workbench

        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('No display')
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        with patch('wifi_migrate.gui.discover', return_value=None):
            self.app = Workbench(self.root)
        self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(args)
        self.app.receive_drop([SOURCE])
        self.wait()
        self.c = self.app.catalog
        self.assertEqual(len(self.c.records), 8)

    def tearDown(self):
        self.assertFalse(self.errors)

    def wait(self):
        deadline = time.monotonic() + 6
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.005)
        self.assertFalse(self.app.busy)

    def test_open_and_rescan_uses_no_export_and_retains_filter(self):
        w = self.app
        with patch('wifi_migrate.gui.new_run') as new, patch('wifi_migrate.gui.export_run') as export:
            with patch('wifi_migrate.gui.filedialog.askopenfilename', return_value=str(SOURCE)):
                w.choose_input()
                self.wait()
            self.assertIsNone(w.run_path)
            c = w.catalog
            c.set_filter('qr')
            c.select_all()
            w.steps[2].invoke()
            self.assertEqual(len(w.records), 5)
            self.assertFalse(w.device_panel.winfo_manager())
            self.assertIsNone(w.scan._image)
            w.scan._reveal()
            w.scan._mark()
            self.assertEqual(w.scan.marked_count, 1)
            w.steps[1].invoke()
            self.assertIsNone(w.scan._image)
            self.assertIs(w.catalog, c)
            self.assertEqual(c.filter, 'qr')
            self.assertEqual(len(c.checked), 5)
            w.steps[2].invoke()
            self.assertEqual(w.scan.marked_count, 1)
            w.show_catalog()
            c.toggle(c.visible[0])
            w.steps[2].invoke()
            self.assertEqual(len(w.records), 4)
            self.assertEqual(w.scan.marked_count, 0)
            new.assert_not_called()
            export.assert_not_called()

    def test_real_click_separates_checkbox_from_row_and_header(self):
        if not self.root.winfo_screenwidth() >= 780:
            self.skipTest('Small test display')
        self.root.geometry('800x560')
        self.root.deiconify()
        self.root.update()
        tree = self.c.tree
        first = self.c.visible[0]

        def click(x, y):
            tree.event_generate('<ButtonPress-1>', x=x, y=y)
            tree.event_generate('<ButtonRelease-1>', x=x, y=y)
            self.root.update()

        x, y, width, height = tree.bbox(first, '#0')
        click(x + width // 2, y + height // 2)
        self.assertEqual(self.c.checked, {first})
        click(x + width + 15, y + height // 2)
        self.assertEqual(self.c.checked, {first})
        self.assertEqual(self.c.current, first)
        self.c.dismiss()
        click(18, 12)
        self.assertEqual(len(self.c.checked), 8)
        click(18, 12)
        self.assertFalse(self.c.checked)

    def test_selection_cache_cannot_leak_an_old_batch(self):
        w = self.app
        c = self.c
        c.set_filter('qr')
        c.toggle(c.visible[0])
        c.migrate()
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'selected'
            with (
                patch('wifi_migrate.gui.new_run', return_value=dest),
                patch('wifi_migrate.gui.messagebox.askyesno', side_effect=[False, True]),
            ):
                w.prepare_files()
                self.assertFalse(dest.exists())
                w.prepare_files()
                self.wait()
            self.assertTrue((dest / 'summary.json').exists())
            w.show_catalog()
            c.migrate()
            self.assertEqual(w.run_path, dest)
            w.show_catalog()
            c.toggle(c.visible[1])
            w.steps[2].invoke()
            self.assertIsNone(w.run_path)
            self.assertEqual(len(w.records), 2)
            self.assertTrue(all(b.instate(['disabled']) for b in w.write_controls))

    def test_report_confirmation_can_stay_in_memory(self):
        w = self.app
        self.c.select_all()
        self.c.migrate()
        with patch('wifi_migrate.gui.record_event') as write:
            dialog = w.confirm_result()
            dialog.count_var.set('2')
            dialog.submit()
            self.assertEqual(w.migration_events[-1]['count'], 2)
            self.assertIsNone(w.run_path)
            write.assert_not_called()
            w._results_dialog.destroy()
        w.clear_result()
        self.assertFalse(w.migration_events)

    def test_busy_or_multiple_drop_does_not_replace_import(self):
        w = self.app
        with patch.object(w, 'read') as read:
            w.receive_drop([SOURCE, SOURCE])
            w.busy = True
            w.receive_drop([SOURCE])
            w.busy = False
            read.assert_not_called()
        self.assertIs(w.catalog, self.c)

    def test_device_setup_is_contextual(self):
        w = self.app
        self.c.select_all()
        self.c.migrate()
        self.assertFalse(w.device_panel.winfo_manager())
        w.route_buttons['adb'].invoke()
        self.assertEqual(w.device_panel.winfo_manager(), 'pack')
        w.route_buttons['qr'].invoke()
        self.assertFalse(w.device_panel.winfo_manager())
        w.show_home()
        self.assertEqual(w.tabs.current, w.home_page)
        self.assertEqual(w.selection_count, 8)

    def test_marked_scan_is_in_report_but_undo_removes_it(self):
        w = self.app
        self.c.select_all()
        self.c.migrate()
        w.scan._reveal()
        w.scan._mark()
        report = w.show_results()
        self.assertEqual(report.highest_stage, 3)
        self.assertEqual(report.events_loaded[-1]['count'], 1)
        report.destroy()
        w.scan._undo()
        self.assertEqual(w.show_results().highest_stage, 0)

    def test_manual_route_survives_connect_and_reset(self):
        w = self.app
        self.c.select_all()
        self.c.migrate()
        w.route_buttons['adb'].invoke()
        w.device_ids['target'].set('synthetic')
        self.assertEqual(w.current_route(), 'adb')
        w.clear_result()
        self.assertIs(w.tabs.current, w.home_page)
        self.assertIsNone(w.records)
        self.assertFalse(w.scan._items)
