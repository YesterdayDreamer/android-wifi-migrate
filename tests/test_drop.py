"""Send synthetic Windows shell drops to a real Tk HWND. No files are read."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch

try:
    import tkinter as tk
except ImportError:
    tk = None

from wifi_migrate.drop import install_drop


class FallbackTests(unittest.TestCase):
    def test_unsupported_platform_does_not_touch_tk(self):
        root = Mock()
        with patch('wifi_migrate.drop.sys.platform', 'linux'):
            self.assertFalse(install_drop(root, Mock()))
        self.assertEqual(root.mock_calls, [])


def send_drop(hwnd, *names):
    """Build a wide DROPFILES block. The receiving window owns the HDROP."""
    block = struct.pack('<IiiII', 20, 0, 0, 0, 1)
    block += ('\0'.join(names) + '\0\0').encode('utf-16-le')
    kernel = c.WinDLL('kernel32')
    kernel.GlobalAlloc.argtypes = [w.UINT, c.c_size_t]
    kernel.GlobalAlloc.restype = w.HANDLE
    kernel.GlobalLock.argtypes = [w.HANDLE]
    kernel.GlobalLock.restype = w.LPVOID
    kernel.GlobalUnlock.argtypes = [w.HANDLE]
    handle = kernel.GlobalAlloc(2, len(block))
    ptr = kernel.GlobalLock(handle)
    if not ptr:
        raise c.WinError()
    c.memmove(ptr, block, len(block))
    kernel.GlobalUnlock(handle)
    send = c.WinDLL('user32').SendMessageW
    send.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    send.restype = c.c_ssize_t
    send(hwnd, 0x0233, handle, 0)


@unittest.skipUnless(sys.platform == 'win32' and tk is not None, 'Windows Tk required')
class DropTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.close)
        self.errors = []
        self.root.report_callback_exception = lambda *exc: self.errors.append(exc)

    def close(self):
        if self.root is not None:
            self.root.destroy()
        self.assertEqual(self.errors, [])

    def install(self, callback):
        self.assertTrue(install_drop(self.root, callback))
        hwnd = int(self.root.wm_frame(), 0)
        get_style = c.WinDLL('user32').GetWindowLongW
        get_style.argtypes = [w.HWND, c.c_int]
        get_style.restype = w.LONG
        self.assertTrue(get_style(hwnd, -20) & 0x10)
        return hwnd

    def test_drop_is_deferred_and_preserves_unicode_long_names_and_order(self):
        handler = Mock()
        hwnd = self.install(handler)
        names = [r'C:\测试 路径\网络 📶.json', r'C:\测试 路径\WLAN']
        long_name = 'C:\\' + '层级\\' * 100 + '档案.csv'
        send_drop(hwnd, *names)
        send_drop(hwnd, long_name)
        handler.assert_not_called()
        self.root.update()
        self.assertEqual([call.args[0] for call in handler.call_args_list],
                         [list(map(Path, names)), [Path(long_name)]])

    def test_handler_exception_stays_in_tk_and_does_not_break_future_drops(self):
        handler = Mock(side_effect=[RuntimeError('synthetic'), None])
        hwnd = self.install(handler)
        send_drop(hwnd, r'C:\first.xml')
        self.root.update()
        self.assertEqual(self.errors.pop()[0], RuntimeError)
        send_drop(hwnd, r'C:\second.xml')
        self.root.update()
        self.assertEqual(handler.call_count, 2)

    def test_failed_binding_detaches_and_allows_retry(self):
        with patch.object(self.root, 'bind', side_effect=tk.TclError('unavailable')):
            self.assertFalse(install_drop(self.root, Mock()))
        handler = Mock()
        hwnd = self.install(handler)
        send_drop(hwnd, r'C:\demo.xml')
        self.root.update()
        handler.assert_called_once_with([Path(r'C:\demo.xml')])

    def test_close_cancels_pending_callbacks(self):
        handler = Mock()
        hwnd = self.install(handler)
        send_drop(hwnd, r'C:\synthetic.adb')
        self.root.destroy()
        self.assertFalse(self.root.tk.call('after', 'info'))
        self.assertFalse(install_drop(self.root, Mock()))
        self.root = None
        handler.assert_not_called()
