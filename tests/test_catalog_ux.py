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
    return normalize([
        {'ssid': 'Demo-Home', 'security_types': [2], 'password': 'fake-key-1'},
        {'ssid': 'Demo-Home', 'security_types': [2], 'password': 'fake-key-2'},
        {'ssid': 'Cafe', 'security_types': [0]},
        {'ssid': 'Guest', 'security_types': [4], 'password': 'fake-key-3'},
    ])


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
        self.app = SimpleNamespace(root=self.root, busy=False, run_path='synthetic',
                                   records=sample(), result_digest=Mock(return_value='sample'),
                                   task=Mock(), open_path=Mock(), use_subset=Mock())
        self.a, self.b, self.c, self.d = [row['id'] for row in self.app.records]
        build_catalog(self.app, self.root)
        self.root.update()
        widgets = [w for frame in self.root.winfo_children() for w in frame.winfo_children()]
        self.tree = next(w for w in widgets if isinstance(w, ttk.Treeview))
        self.entry = next(w for w in widgets if isinstance(w, ttk.Entry))
        self.same_name = next(w for w in widgets if isinstance(w, ttk.Checkbutton))
        self.buttons = {w.cget('text'):w for w in widgets if isinstance(w, ttk.Button)}
        self.summary = next(w for w in widgets if isinstance(w, ttk.Label) and '匹配' in w.cget('text'))

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def search(self, value):
        self.entry.delete(0, 'end')
        self.entry.insert(0, value)
        self.root.update()

    def test_repeated_filter_and_sort_reuse_rows_and_retain_selection(self):
        self.tree.selection_set(self.a, self.c)
        with patch.object(self.tree, 'insert') as insert, patch.object(self.tree, 'delete') as delete:
            self.search('Demo')
            self.assertEqual(self.tree.selection(), (self.a,))
            self.assertTrue(self.tree.exists(self.c))
            self.assertIn('隐藏 1', self.summary.cget('text'))
            self.assertTrue(self.buttons['查看密码'].instate(['disabled']))
            self.search('')
            self.root.tk.call(self.tree.heading('ssid', 'command'))
            self.root.update()
            self.assertEqual(self.tree.get_children(), (self.d, self.a, self.b, self.c))
            self.assertEqual(set(self.tree.selection()), {self.a, self.c})
            insert.assert_not_called()
            delete.assert_not_called()

    def test_hidden_selection_needs_confirmation_and_uses_original_order(self):
        self.tree.selection_set(self.c)
        self.same_name.invoke()
        self.root.update()
        self.tree.selection_set(self.a)
        self.root.update()
        with patch('wifi_migrate.catalog_ui.messagebox.askyesno', return_value=False) as ask:
            self.buttons['迁移所选 →'].invoke()
            ask.assert_called_once()
            self.app.task.assert_not_called()
        with patch('wifi_migrate.catalog_ui.messagebox.askyesno', return_value=True), \
                patch('wifi_migrate.catalog_ui.export_run', return_value={'records':2}) as export:
            self.buttons['迁移所选 →'].invoke()
            _, work, done = self.app.task.call_args.args
            self.buttons['清空选择'].invoke()
            done(work())
            self.assertEqual([r['id'] for r in export.call_args.args[0]], [self.a, self.c])
            self.app.use_subset.assert_called_once()
        self.buttons['重置筛选'].invoke()
        self.root.update()
        self.assertFalse(self.tree.selection())

    def test_no_selection_follows_current_search_even_before_idle_refresh(self):
        self.entry.insert(0, 'Cafe')
        self.buttons['导出所选'].invoke()
        with patch('wifi_migrate.catalog_ui.export_run', return_value={}) as export:
            self.app.task.call_args.args[1]()
            self.assertEqual([r['id'] for r in export.call_args.args[0]], [self.c])
        self.search('no-such-network')
        self.assertTrue(self.buttons['导出所选'].instate(['disabled']))
        self.assertTrue(self.buttons['全选匹配'].instate(['disabled']))
        self.assertTrue(self.buttons['生成 PDF'].instate(['disabled']))
        self.buttons['重置筛选'].invoke()
        self.buttons['全选匹配'].invoke()
        self.assertEqual(len(self.tree.selection()), 4)

    def test_destroy_cancels_queued_filter(self):
        self.entry.insert(0, 'demo')
        for frame in self.root.winfo_children():
            frame.destroy()
        self.root.update()
        self.assertFalse(self.root.tk.call('after', 'info'))
