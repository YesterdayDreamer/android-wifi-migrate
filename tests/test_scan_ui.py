"""Embedded scanner regressions using fictional credentials and no device."""
import importlib.util
import unittest
from unittest.mock import patch

from wifi_migrate.core import normalize, qr_payload

try:
    import tkinter as tk
except ImportError:
    tk = None


@unittest.skipIf(tk is None, 'Tk unavailable')
class ScanTests(unittest.TestCase):
    def setUp(self):
        from wifi_migrate.scan_ui import ScanPanel
        try:
            root = self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('Tk display unavailable')
        self.addCleanup(root.destroy)
        self.errors = []
        root.report_callback_exception = lambda *args: self.errors.append(args)
        root.geometry('710x252')
        self.panel = ScanPanel(root)
        self.panel.pack(fill='both', expand=True)
        self.rows = normalize([
            {'ssid': 'Demo-中文;:', 'security_types': [2, 4], 'password': 'demo-1', 'hidden': True},
            {'ssid': 'Demo-中文;:', 'security_types': [2], 'password': 'demo-2'},
            {'ssid': 'Demo-Guest', 'security_types': [0]},
            {'ssid': 'Demo-Unsupported', 'security_types': [3]},
        ])
        self.panel.load(self.rows)
        root.update()

    def tearDown(self):
        self.assertFalse(self.errors)

    def reveal(self):
        self.panel.tile.event_generate('<Button-1>')
        self.root.update()

    @unittest.skipUnless(importlib.util.find_spec('zxingcpp'), 'optional decoder unavailable')
    def test_rendered_code_roundtrips_and_tracks_same_name_replacement(self):
        from PIL import ImageTk
        import zxingcpp
        self.reveal()
        for row in self.rows[:2]:
            decoded = zxingcpp.read_barcode(ImageTk.getimage(self.panel._photo).convert('L'))
            self.assertEqual(decoded.text, qr_payload(row)[0])
            self.panel.next.invoke()

    def test_lazy_display_and_discard_on_hide(self):
        panel = self.panel
        with patch('wifi_migrate.scan_ui.qr_payload') as render:
            panel.load(self.rows)
            panel.next.invoke()
            panel.prev.invoke()
            render.assert_not_called()
        self.assertIn('跳过 1', panel.skipped['text'])
        self.assertIn('仅兼容 WPA2', panel.security['text'])
        self.assertIsNone(panel._photo)
        self.assertTrue(panel.mark.instate(['disabled']))
        self.reveal()
        name = str(panel._photo)
        panel.mark.invoke()
        self.root.update()
        self.assertIn('已核对 1 / 3', panel.progress['text'])
        self.assertNotIn(name, self.root.tk.call('image', 'names'))
        self.assertNotIn('仅兼容 WPA2', panel.security['text'])
        panel.pack_forget()
        self.root.update()
        self.assertIsNone(panel._photo)
        self.assertIsNone(panel._image)
        self.assertIn('已核对 1 / 3', panel.progress['text'])
        panel.load([])
        self.assertFalse(panel._items)
        self.assertEqual(panel.name['text'], '没有可扫码的网络')
        self.assertTrue(panel.undo.instate(['disabled']))

    def test_wrap_to_pending_then_hide_and_undo(self):
        p = self.panel
        p.next.invoke()
        self.reveal()
        p.mark.invoke()
        self.assertIn('第 3', p.position['text'])
        p.mark.invoke()
        self.assertIn('第 1', p.position['text'])
        p.mark.invoke()
        self.assertIn('全部核对', p.hint['text'])
        self.assertIsNone(p._photo)
        p.undo.invoke()
        self.assertIn('已核对 2 / 3', p.progress['text'])
        self.assertIn('第 1', p.position['text'])
        self.assertIsNone(p._photo)
        p.undo.invoke()
        self.assertIn('第 3', p.position['text'])
        self.assertTrue(p.mark.instate(['disabled']))

    def test_bad_code_skipped_without_invalidating_prior_progress(self):
        p = self.panel
        bad = dict(self.rows[0], password='A' * 7000)
        p.load([bad, *self.rows])
        p.next.invoke()
        self.reveal()
        p.mark.invoke()
        p.prev.invoke()
        p.prev.invoke()
        self.assertIsNone(p._photo)
        self.assertIn('跳过 2', p.skipped['text'])
        self.assertIn('已核对 1 / 3', p.progress['text'])
        self.assertEqual(p.badge['text'], '已核对')
        p.undo.invoke()
        self.assertIn('第 1', p.position['text'])

    def test_empty_and_small_screen_layout(self):
        p = self.panel
        for size in ('710x252', '805x340'):
            self.root.geometry(size)
            self.root.update()
            for widget in (p.mark, p.undo, p.prev, p.next, p.name, p.security, p.progress):
                self.assertTrue(widget.winfo_ismapped())
                self.assertGreaterEqual(widget.winfo_width(), widget.winfo_reqwidth())
                self.assertLessEqual(widget.winfo_rooty() + widget.winfo_height(),
                                     p.winfo_rooty() + p.winfo_height())
        p.load(self.rows[-1:])
        self.reveal()
        self.assertIsNone(p._photo)
        self.assertTrue(all(b.instate(['disabled']) for b in (p.mark, p.undo, p.prev, p.next)))
