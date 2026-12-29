"""Explicit ADB settings. Checking the client never starts the server or scans phones."""

from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import webbrowser

from .adb_runtime import (
    ADB_NAME,
    OFFICIAL_PAGE,
    adb_version,
    bundled_adb,
    install_platform_tools,
    install_windows_adb,
    remember,
)
from .errors import MigrationError
from .skin import BG, PAPER, TEAL, MUTED, WARN, MINT, icon, label, card, ScrollPage


def source_label(path):
    if not path:
        return '未配置 ADB'
    return '内置 ADB' if Path(path) == bundled_adb() else '本机 ADB'


class AdbSettings(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.withdraw()
        self.app = app
        self.title('配置 ADB  ·  WiFi Migrate')
        self.configure(bg=BG)
        self.transient(app.root)
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.bind('<Escape>', self.close)
        self.buttons = []
        top = tk.Frame(self, bg=BG)
        top.pack(fill='x', padx=21, pady=(19, 14))
        label(top, image=icon(self, 'usb', TEAL, 44, MINT), bg=BG).pack(side='left', padx=(0, 12))
        label(top, '配置 ADB', 15, True, bg=BG).pack(anchor='w')
        label(top, '只检查电脑上的连接工具，不会查找或更改手机。', 9, color=MUTED, bg=BG).pack(anchor='w')
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(side='bottom', fill='x', padx=20, pady=(12, 16))
        self.finish = ttk.Button(bottom, text='完成', style='Primary.TButton', command=self.close, width=8)
        self.finish.pack(side='right')
        self.cancel = ttk.Button(bottom, text='取消下载', command=self.cancel_download)
        self.info = label(bottom, '', 9, color=MUTED, bg=BG, anchor='w', justify='left', wraplength=383)
        self.info.pack(side='left', fill='x', expand=True)
        outer, box = card(self, 0)
        outer.pack(fill='both', expand=True, padx=20)
        scroller = ScrollPage(box, padding=(18, 15))
        scroller.pack(fill='both', expand=True)
        body = scroller.body
        summary = ttk.Frame(body)
        summary.pack(fill='x')
        self.badge = label(summary, '', 10, True, TEAL, MINT)
        self.badge.configure(padx=10, pady=5)
        self.badge.pack(side='left')
        self.version = label(summary, '', 11, True)
        self.version.pack(side='left', padx=10)
        self.test_button = self.button(summary, '测试当前 ADB', self.check)
        self.path = label(body, anchor='w', color=MUTED, size=9, justify='left', wraplength=500)
        self.path.pack(fill='x', pady=(9, 13))
        self.path.bind('<Configure>', lambda e: self.path.configure(wraplength=max(200, e.width - 3)))
        self.builtin = self.choice(body, '', '', '切换到内置', self.restore)
        self.choose_button = self.choice(
            body,
            '使用已有工具',
            '选择已安装的 Platform Tools 中的 ' + ADB_NAME + '。',
            '选择本地文件…',
            self.choose,
        )
        if sys.platform == 'win32':
            self.offline_button = self.choice(
                body,
                '离线配置',
                '选择 Google 原版 platform-tools_r35.0.2-win.zip。',
                '导入 ZIP…',
                self.import_zip,
            )
        else:
            self.download_button = self.choice(
                body, 'Google Platform Tools', '需要联网，已有下载将优先复用。', '下载或复用…', self.download
            )
        ttk.Button(
            body,
            text='查看 Google 下载页和条款  ↗',
            style='Quiet.TButton',
            command=lambda: webbrowser.open(OFFICIAL_PAGE),
            padding=(0, 4),
        ).pack(anchor='w')
        self.minsize(480, 340)
        width = min(self.winfo_screenwidth() - 36, max(610, round(self.winfo_fpixels('1i') * 5.35)))
        height = min(self.winfo_screenheight() - 88, max(480, round(self.winfo_fpixels('1i') * 4.1)))
        root = app.root
        x = max(
            0,
            min(
                self.winfo_screenwidth() - width - 18,
                root.winfo_rootx() + (root.winfo_width() - width) // 2,
            ),
        )
        y = max(
            30,
            min(
                self.winfo_screenheight() - height - 55,
                root.winfo_rooty() + (root.winfo_height() - height) // 2,
            ),
        )
        self.geometry(f'{width}x{height}+{x}+{y}')
        self.refresh()
        self.deiconify()
        self.grab_set()
        self.focus_set()
        if self.current and Path(self.current) == bundled_adb():
            self.check()
        elif self.current:
            self.info.configure(text='点击「测试当前 ADB」检查版本和可用性。')
        else:
            self.info.configure(text='请先选择一种 ADB 来源。', fg=WARN)

    @property
    def current(self):
        return self.app.adb_path.get()

    def choice(self, parent, title, hint, caption, callback):
        tk.Frame(parent, bg='#E3EBED', height=1).pack(fill='x')
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=10)
        button = self.button(row, caption, callback)
        button.heading = label(row, title, 10, True)
        button.heading.pack(anchor='w')
        button.note = note = label(row, hint, 9, color=MUTED, justify='left', anchor='w', wraplength=325)
        note.pack(fill='x', pady=(3, 0))
        note.bind('<Configure>', lambda e: note.configure(wraplength=max(160, e.width - 2)))
        return button

    def button(self, row, caption, callback):
        b = ttk.Button(row, text=caption, command=callback, style='White.TButton', cursor='hand2', width=11)
        b.pack(side='right')
        self.buttons.append(b)
        return b

    def refresh(self):
        path = self.current
        included = bundled_adb()
        active = included and path and Path(path) == included
        self.badge.configure(text=source_label(path))
        self.path.configure(text=path or '当前没有可用路径。')
        setup = not included and sys.platform == 'win32'
        self.builtin.heading.configure(text='自动配置 ADB' if setup else '使用内置版本')
        self.builtin.note.configure(
            text=(
                '从 Google 下载 35.0.2，校验后可离线使用。'
                if setup
                else '程序目录中的 platform-tools，无需修改环境变量。'
            )
        )
        self.builtin.configure(
            text=(
                '一键配置…' if setup else '正在使用' if active else '切换到内置' if included else '未随包提供'
            ),
            style='Solid.TButton' if setup and not path else 'White.TButton',
        )
        for button in self.buttons:
            blocked = (
                self.app.busy
                or button == self.test_button
                and not path
                or button == self.builtin
                and (active or not included and not setup)
            )
            button.state(['disabled' if blocked else '!disabled'])
        self.finish.state(['disabled' if self.app.busy else '!disabled'])
        if self.app.download_cancel is not None:
            self.cancel.pack(side='right', before=self.finish, padx=8)
        else:
            self.cancel.pack_forget()

    def close(self, event=None):
        if self.app.busy:
            return
        self.app.adb_dialog = None
        self.destroy()

    def cancel_download(self):
        self.cancel.configure(state='disabled')
        self.app.cancel_download()
        self.info.configure(text='正在取消下载…')

    def run(self, text, work, change):
        if self.app.busy:
            return
        self.info.configure(fg=MUTED, text=text)

        def done(result):
            path, version = result
            if change:
                self.app.runtime_ready(result)
            self.app.adb_checked = (str(path), version)
            self.app.refresh_adb_badges()
            self.version.configure(text=version, fg=TEAL)
            self.info.configure(
                fg=TEAL,
                text='已切换，点击「查找设备」重新连接。' if change else '检查通过，ADB 可以正常运行。',
            )
            self.refresh()

        def failed(message):
            if not change:
                self.version.configure(text='检查失败', fg=WARN)
                self.app.adb_checked = (self.current, None)
                self.app.refresh_adb_badges()
            self.info.configure(text=message, fg=WARN)
            self.refresh()

        self.app.task(text, work, done, on_error=failed)
        self.refresh()

    def check(self):
        path = self.current
        if path:
            self.version.configure(text='检查中…', fg=MUTED)
            self.run('正在检查 ADB 版本…', lambda: (path, adb_version(path)), False)

    def choose(self):
        path = filedialog.askopenfilename(
            parent=self,
            title='选择 Android Platform Tools 中的 ' + ADB_NAME,
            filetypes=[('Android Debug Bridge', ADB_NAME), ('所有文件', '*')],
        )
        if path:
            self.run('正在验证所选文件…', lambda: remember(path), True)

    def restore(self):
        path = bundled_adb()
        if path:
            self.run('正在验证内置工具…', lambda: remember(path), True)
        elif sys.platform == 'win32':
            self.download()
        else:
            self.refresh()
            self.info.configure(text='内置文件不完整，请重新解压程序。', fg=WARN)

    def import_zip(self):
        path = filedialog.askopenfilename(
            parent=self,
            title='选择 Google 官方 platform-tools_r35.0.2-win.zip',
            filetypes=[('Platform Tools 35.0.2', '*.zip')],
        )
        if path:
            self.run('正在校验离线包…', lambda: install_windows_adb(lambda *_: None, archive=path), True)

    def download(self):
        if not messagebox.askokcancel(
            'Google Platform Tools',
            (
                '从 Google 下载 Windows Platform Tools 35.0.2（约 6.4 MB）。校验成功后将 ADB 放在程序旁，'
                '目录已占用或不可写时使用本机缓存。'
                if sys.platform == 'win32'
                else '将复用已下载的工具，或从 Google 下载到本机并切换。'
            )
            + '\n\n请先阅读 Google 下载页的 Android SDK 条款。同意并继续？',
            parent=self,
        ):
            return
        cancel = self.app.download_cancel = threading.Event()
        self.cancel.configure(state='normal')

        def progress(size, total):
            if cancel.is_set():
                raise MigrationError('已取消下载。')
            self.app.events.put(('progress', (size, total), None))

        self.run('正在准备 Platform Tools…', lambda: install_platform_tools(progress), True)
