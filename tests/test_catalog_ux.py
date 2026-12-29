"""Synthetic records only. No phone, network, or saved Wi-Fi access."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from wifi_migrate.catalog import CatalogIndex
from wifi_migrate.core import normalize

try:
    import tkinter as tk
    from tkinter import ttk
except ImportError:
    tk = None


def sample():
    return normalize(
        [
            {'ssid': 'Demo-Home', 'security_types': [2], 'password': 'fake-key-1'},
            {'ssid': 'Demo-Home', 'security_types': [2], 'password': 'fake-key-2'},
            {'ssid': 'Cafe', 'security_types': [0]},
            {'ssid': 'Guest', 'security_types': [4], 'password': 'fake-key-3'},
        ]
    )


class IndexTests(unittest.TestCase):
    def test_search_uses_only_displayed_columns_and_preserves_distinct_ids(self):
        rows = sample()
        index = CatalogIndex(rows)
        a, b, c, d = [row['id'] for row in rows]
        self.assertEqual(index.matching('hOME'), [a, b])
        self.assertEqual(index.matching('密码冲突'), [a, b])
        self.assertEqual(index.matching('wpa3'), [d])
        self.assertEqual(index.matching('fake-key'), [])
        self.assertEqual(index.matching('open', same_name=True), [])
        self.assertEqual(index.matching(same_name=True), [a, b])
        self.assertEqual(index.matching(reverse=True), [d, a, b, c])
        self.assertEqual(index.matching(column=2, reverse=True)[:2], [a, b])
        self.assertEqual(index.matching('可生成二维码'), [c])
        self.assertEqual(index.matching('仅 App 候选'), [d])
        self.assertEqual(rows, sample())


@unittest.skipIf(tk is None, 'Tk unavailable')
class CatalogWindowTests(unittest.TestCase):
    def setUp(self):
        from wifi_migrate.catalog_ui import build_catalog

        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('Tk display unavailable')
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.errors = []
        self.root.report_callback_exception = lambda *error: self.errors.append(error)
        self.app = SimpleNamespace(
            root=self.root,
            busy=False,
            run_path='synthetic',
            records=sample(),
            result_digest=Mock(return_value='sample'),
            task=Mock(),
            open_path=Mock(),
            use_subset=Mock(),
        )
        self.a, self.b, self.c, self.d = [row['id'] for row in self.app.records]
        self.app.selection_changed = Mock()
        self.app.transfer_rows = Mock()
        self.app.status = tk.StringVar(self.root)
        self.catalog = build_catalog(self.app, self.root)
        self.root.update()
        self.tree = self.catalog.tree
        self.entry = self.catalog.entry
        self.summary = self.catalog.summary

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def search(self, value):
        self.entry.delete(0, 'end')
        self.entry.insert(0, value)
        self.root.update()

    def test_repeated_filter_and_sort_reuse_rows_and_retain_selection(self):
        c = self.catalog
        c.set_checked({self.a, self.c})
        with patch.object(self.tree, 'insert') as insert, patch.object(self.tree, 'delete') as delete:
            self.search('Demo')
            self.assertEqual(c.checked, {self.a, self.c})
            self.assertTrue(self.tree.exists(self.c))
            self.assertIn('隐藏 1', self.summary.cget('text'))
            self.search('')
            self.root.tk.call(self.tree.heading('ssid', 'command'))
            self.root.update()
            self.assertEqual(self.tree.get_children(), (self.d, self.a, self.b, self.c))
            self.assertEqual(c.checked, {self.a, self.c})
            insert.assert_not_called()
            delete.assert_not_called()

    def test_hidden_selection_needs_confirmation_and_uses_original_order(self):
        c = self.catalog
        c.toggle(self.c)
        c.set_filter('same')
        c.toggle(self.a)
        with patch('wifi_migrate.catalog_ui.messagebox.askyesno', return_value=False) as ask:
            c.go.invoke()
            ask.assert_called_once()
            self.app.transfer_rows.assert_not_called()
        with patch('wifi_migrate.catalog_ui.messagebox.askyesno', return_value=True):
            c.go.invoke()
            self.assertEqual([r['id'] for r in self.app.transfer_rows.call_args.args[0]], [self.a, self.c])
        c.keep_visible()
        self.assertEqual(c.checked, {self.a})
        c.clear_selection()
        c.reset_filters()
        self.assertFalse(c.checked)

    def test_no_selection_never_exports_the_current_search(self):
        c = self.catalog
        self.entry.insert(0, 'Cafe')
        with patch('wifi_migrate.catalog_ui.new_run') as output:
            c.export_selected()
            c.migrate()
            output.assert_not_called()
        self.assertTrue(c.go.instate(['disabled']))
        self.app.task.assert_not_called()
        self.app.transfer_rows.assert_not_called()
        c.select_all()
        self.assertEqual(c.checked, {self.c})
        c.reset_filters()
        c.toggle_all()
        self.assertEqual(len(c.checked), 4)
        c.toggle_all()
        self.assertFalse(c.checked)
        self.search('not found')
        c.select_all()
        self.assertFalse(c.checked)

    def test_details_do_not_implicitly_select_or_reveal_passwords(self):
        c = self.catalog
        c.details(self.a)
        self.assertFalse(c.checked)
        self.assertNotIn('fake-key', c.passwd.get())
        c.toggle_key()
        self.assertEqual(c.passwd.get(), 'fake-key-1')
        c.details(self.b)
        self.assertNotIn('fake-key', c.passwd.get())
        c.toggle_key()
        self.search('Cafe')
        self.assertIsNone(c.current)
        self.assertNotIn('fake-key', c.passwd.get())

    def test_filter_classes_and_selection_are_distinct(self):
        c = self.catalog
        c.set_filter('qr')
        self.assertEqual(set(c.visible), {self.a, self.b, self.c})
        c.set_filter('check')
        self.assertEqual(set(c.visible), {self.a, self.b, self.d})
        c.set_filter('same')
        c.select_all()
        self.assertEqual(c.checked, {self.a, self.b})
        c.details(self.b)
        self.assertEqual(self.tree.selection(), (self.b,))
        self.assertEqual(c.checked, {self.a, self.b})

    def test_destroy_cancels_queued_filter(self):
        self.entry.insert(0, 'demo')
        for frame in self.root.winfo_children():
            frame.destroy()
        self.root.update()
        self.assertFalse(self.root.tk.call('after', 'info'))
