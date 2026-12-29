"""Windows shell file drops for Tk. Only pass paths to the UI, never open them."""
from __future__ import annotations

import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import sys

WM_DROPFILES = 0x0233
WM_NCDESTROY = 0x0082


def _api(library, name, result, *args):
    function = getattr(library, name)
    function.argtypes, function.restype = args, result
    return function


def _paths(query, handle):
    paths = []
    for index in range(query(handle, 0xffffffff, None, 0)):
        size = query(handle, index, None, 0)
        if not size:
            return []
        buffer = c.create_unicode_buffer(size + 1)
        if query(handle, index, buffer, size + 1) != size:
            return []
        paths.append(Path(buffer.value))
    return paths


def install_drop(root, on_paths) -> bool:
    """Enable shell drops on the Tk main thread. Return False for dialog-only mode."""
    if sys.platform != 'win32':
        return False
    from tkinter import TclError

    try:
        # Before layout wm_frame() can still refer to Tk's inner drawing surface.
        root.update_idletasks()
        hwnd = int(root.wm_frame(), 0)
        if not hwnd or hasattr(root, '_wifi_drop_proc'):
            return False
        shell = c.WinDLL('shell32')
        common = c.WinDLL('comctl32')
        accept = _api(shell, 'DragAcceptFiles', None, w.HWND, w.BOOL)
        query = _api(shell, 'DragQueryFileW', w.UINT, w.HANDLE, w.UINT, w.LPWSTR, w.UINT)
        finish = _api(shell, 'DragFinish', None, w.HANDLE)
        params = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        proc_type = c.WINFUNCTYPE(c.c_ssize_t, *params, c.c_size_t, c.c_size_t)
        attach = _api(common, 'SetWindowSubclass', w.BOOL, w.HWND, proc_type, c.c_size_t, c.c_size_t)
        detach = _api(common, 'RemoveWindowSubclass', w.BOOL, w.HWND, proc_type, c.c_size_t)
        forward = _api(common, 'DefSubclassProc', c.c_ssize_t, *params)
    except (AttributeError, OSError, TclError, ValueError):
        return False

    pending = set()

    def enqueue(paths):
        def deliver():
            pending.discard(token)
            on_paths(paths)
        token = root.after_idle(deliver)
        pending.add(token)

    @proc_type
    def process(window, message, wp, lp, subclass_id, _data):
        if message == WM_DROPFILES:
            try:
                paths = _paths(query, wp)
                if paths:
                    enqueue(paths)
            except (OSError, TclError, ValueError, OverflowError):
                pass
            finally:
                finish(wp)
            return 0
        if message == WM_NCDESTROY:
            detach(window, root._wifi_drop_proc, subclass_id)
        return forward(window, message, wp, lp)

    def close(event):
        if event.widget is root:
            for token in pending:
                root.after_cancel(token)
            pending.clear()
            accept(hwnd, False)
            if detach(hwnd, process, 1):
                del root._wifi_drop_proc

    if not attach(hwnd, process, 1, 0):
        return False
    # comctl32 holds a raw pointer, so keep the Python callback alive until detach.
    root._wifi_drop_proc = process
    try:
        root.bind('<Destroy>', close, add='+')
    except TclError:
        if detach(hwnd, process, 1):
            del root._wifi_drop_proc
        return False
    accept(hwnd, True)
    return True
