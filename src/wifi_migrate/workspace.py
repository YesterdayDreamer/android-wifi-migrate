"""Navigation and context-sensitive surfaces for the desktop workbench."""

import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from . import __version__
from .home import build_home
from .adb_ui import source_label
from .drop import install_drop
from .skin import BG, PAPER, LINE, INK, MUTED, TEAL, MINT, NAV, ACTIVE, ScrollPage, icon, label, card, popup
from .scan_ui import ScanPanel


class Deck(ttk.Frame):
    """Show one page without allowing a tab gesture to bypass the selection gate."""

    def __init__(self, parent, changed, **kw):
        super().__init__(parent, **kw)
        self.pages = []
        self.changed = changed
        self.current = None

    def add(self, page):
        self.pages.append(page)

    def select(self, page=None):
        if page is None:
            return str(self.current)
        if isinstance(page, int):
            page = self.pages[page]
        if page == self.current:
            return
        if self.current:
            self.current.pack_forget()
        self.current = page
        page.pack(fill='both', expand=True)
        self.changed(page)


class Workspace:
    def build_shell(self):
        root = self.root
        root.title(f'WiFi Migrate   ·   {__version__}   本地试用')
        width, height = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f'{min(1120,width-32)}x{min(748,height-88)}')
        root.minsize(min(790, width - 16), min(560, height - 72))
        root.grid_columnconfigure(1, weight=1)
        root.grid_rowconfigure(1, weight=1)
        self.selection_count = 0
        self.catalog = None
        self.nav = tk.Frame(root, bg=NAV)
        self.brand = tk.Frame(self.nav, bg=NAV)
        label(self.brand, image=icon(root, 'wifi', '#173F43', 40, '#60DFC0'), bg=NAV).pack(side='left')
        self.name = label(self.brand, 'WiFi Migrate', 14, True, PAPER, NAV)
        self.name.pack(side='left', padx=(10, 0))
        self.adb_buttons = {}
        self.steps = []
        for i, command in enumerate([self.show_home, self.show_catalog, self.start_transfer]):
            b = ttk.Button(self.nav, style='Nav.TButton', command=command, cursor='hand2')
            self.steps.append(b)
        self.active_bar = tk.Frame(self.nav, bg='#5AE0C0')
        self.rail_info = tk.Frame(self.nav, bg='#1A3B46', padx=14, pady=13)
        label(self.rail_info, '本次任务', 9, True, '#99BFC6', '#1A3B46').pack(anchor='w')
        self.rail_summary = label(
            self.rail_info, '等待导入备份', 10, True, '#F3FCFC', '#1A3B46', justify='left'
        )
        self.rail_summary.pack(anchor='w', pady=(6, 1))
        self.task_track = tk.Frame(self.rail_info, height=4, bg='#325662')
        self.task_track.pack(fill='x', pady=(9, 0))
        self.task_fill = tk.Frame(self.task_track, bg='#5AE0C0')
        self.adb_tool = ttk.Button(
            self.nav,
            style='Nav.TButton',
            image=icon(root, 'usb', '#B5D0D4', 19),
            compound='left',
            text='   配置 ADB',
            command=self.configure_adb,
            cursor='hand2',
        )
        self.tools = ttk.Button(
            self.nav,
            style='Nav.TButton',
            image=icon(root, 'folder', '#B5D0D4', 19),
            compound='left',
            text='   文件与归档',
            command=self.file_menu,
            cursor='hand2',
        )
        self.help = ttk.Button(
            self.nav,
            style='Nav.TButton',
            image=icon(root, 'help', '#B5D0D4', 19),
            text='   使用帮助',
            compound='left',
            command=self.quick_help,
            cursor='hand2',
        )
        self.build_content()
        self.nav_width = max(212, self.name.winfo_reqwidth() + 88)
        self.small = None
        self.layout(min(width - 32, 1120), min(height - 88, 748))
        self.tabs.select(self.home_page)
        self.update_controls()
        root.bind('<Configure>', self.resized, add='+')
        root.bind('<Control-o>', lambda _: self.choose_input(preview=True))
        root.bind('<Control-Shift-O>', lambda _: self.choose_input(preview=True))
        root.bind('<Control-f>', lambda _: self.focus_query())
        root.bind('<F1>', lambda _: self.quick_help())
        root.bind('<Unmap>', self.on_minimize, add='+')
        root.bind('<FocusOut>', self.on_minimize, add='+')
        if install_drop(root, self.receive_drop):
            self.drop_hint.configure(text='或直接拖入文件')

    def build_content(self):
        main = self.main = tk.Frame(self.root, bg=BG)
        main.grid(row=1, column=1, sticky='nsew')
        footer = tk.Frame(main, bg=BG)
        footer.pack(side='bottom', fill='x')
        self.progress = ttk.Progressbar(footer, mode='indeterminate')
        self.cancel_download_button = ttk.Button(footer, text='取消下载', command=self.cancel_download)
        self.status_line = label(
            footer,
            '',
            9,
            color=MUTED,
            bg=BG,
            textvariable=self.status,
            anchor='w',
            justify='left',
            wraplength=830,
        )
        self.status_line.pack(side='left', pady=(10, 0), fill='x', expand=True)
        footer.bind('<Configure>', lambda e: self.status_line.configure(wraplength=max(260, e.width - 95)))
        self.tabs = Deck(main, self.page_changed, style='Page.TFrame')
        self.tabs.pack(fill='both', expand=True)
        self.home_page, self.source_page, self.catalog_page, self.target_page = (
            ttk.Frame(self.tabs, style='Page.TFrame') for _ in range(4)
        )
        for page in (self.home_page, self.source_page, self.catalog_page, self.target_page):
            self.tabs.add(page)
        # Keep contextual commands registered even when they live in a popup.
        self.clear_button = self.command(main, '清空列表', self.clear_result)
        self.export_all_button = self.command(main, '导出全部', self.export_preview)
        build_home(self, self.home_page)
        self.build_source(self.source_page)
        top = self.page_heading(self.catalog_page, '选择网络', '', self.summary)
        self.action(top, '  合并其他备份', self.merge_file).configure(
            image=icon(top, 'plus', TEAL, 16), compound='left'
        )
        self.catalog_body = ttk.Frame(self.catalog_page, style='Page.TFrame')
        self.catalog_body.pack(fill='both', expand=True)
        self.build_target(self.target_page)
        self.build_devices()

    def page_heading(self, page, title, note, variable=None):
        row = ttk.Frame(page, style='Page.TFrame')
        row.pack(fill='x', pady=(0, 14))
        block = ttk.Frame(row, style='Page.TFrame')
        block.pack(side='left', fill='x', expand=True)
        label(block, title, 19, True, bg=BG).pack(anchor='w')
        label(block, note, color=MUTED, bg=BG, textvariable=variable).pack(anchor='w', pady=(5, 0))
        right = ttk.Frame(row, style='Page.TFrame')
        right.pack(side='right')
        return right

    def layout(self, width, height):
        small = width < self.nav_width + 754 or height < 650
        if self.small == small:
            return
        self.small = small
        for w in self.nav.winfo_children():
            w.pack_forget()
        self.nav.grid_forget()
        self.nav.pack_propagate(False)
        self.main.grid_configure(padx=14 if small else 32, pady=(12, 10) if small else (27, 16))
        if small:
            self.nav.configure(height=54)
            self.nav.grid(row=0, column=0, columnspan=2, sticky='ew')
            self.name.pack_forget()
            self.brand.pack(side='left', padx=12)
            for b in self.steps:
                b.pack(side='left', padx=2)
            for b in (self.help, self.tools, self.adb_tool):
                b.configure(text='', padding=9)
                b.pack(side='right', padx=4)
        else:
            self.nav.configure(width=self.nav_width)
            self.nav.grid(row=1, column=0, sticky='ns')
            self.name.pack(side='left', padx=(10, 0))
            self.brand.pack(anchor='w', padx=17, pady=(27, 46))
            for b in self.steps:
                b.pack(fill='x', padx=14, pady=4)
            for b, text in (
                (self.help, '   使用帮助'),
                (self.tools, '   文件与归档'),
                (self.adb_tool, '   配置 ADB'),
            ):
                b.configure(text=text, padding=(12, 10))
                b.pack(side='bottom', fill='x', padx=14, pady=(0, 18 if b is self.help else 4))
            self.rail_info.pack(side='bottom', fill='x', padx=15, pady=14)
        self.sync_steps()
        self.target_feedback()

    def resized(self, event):
        if event.widget is self.root:
            self.layout(event.width, event.height)

    def sync_steps(self):
        active = self.tabs.current
        count = len(self.full_result[0]) if self.full_result else len(self.records or ())
        if active is self.target_page:
            self.selection_count = len(self.records or ())
        titles = ['导入来源', '选择网络', '迁移到新机']
        selected = 2 if active is self.target_page else 1 if active is self.catalog_page else 0
        for i, b in enumerate(self.steps):
            blocked = self.busy or (i == 1 and not count) or (i == 2 and not self.selection_count)
            completed = (i == 0 and count) or (i == 1 and self.selection_count)
            checked = completed and i < selected
            b.configure(
                image=icon(self.root, 'check', '#5AE0C0', 19) if checked else '',
                compound='left',
                text=('    ' if checked else f'0{i+1}    ') + titles[i],
                style='Current.TButton' if selected == i else 'Nav.TButton',
                padding=(12, 8 if self.small else 14),
            )
            b.state(['disabled' if blocked else '!disabled'])
        active_button = self.steps[selected]
        self.active_bar.place_forget()
        if not self.small:
            self.active_bar.place(in_=active_button, x=0, rely=0.24, relheight=0.52, width=3)
            self.active_bar.lift()
        if not count:
            self.rail_summary.configure(text='等待导入备份')
        else:
            self.rail_summary.configure(
                text=f'已选 {self.selection_count} / {count} 条', wraplength=self.nav_width - 60
            )
        if count and self.selection_count:
            self.task_fill.place(relwidth=self.selection_count / count, relheight=1)
        else:
            self.task_fill.place_forget()
        for button in (self.tools, self.help, self.adb_tool):
            button.state(['disabled' if self.busy else '!disabled'])
        for button in (self.return_button, self.merge_button):
            if not count:
                button.pack_forget()
            elif not button.winfo_manager():
                button.pack(side='left', padx=4)
        if self.catalog:
            self.catalog.enable_actions()

    def selection_changed(self, count):
        if count != self.selection_count:
            self.selection_count = count
            self.sync_steps()

    def page_changed(self, page):
        if page is not self.target_page:
            self.scan.conceal()
        if self.catalog and page is not self.catalog_page:
            self.catalog.hide_password()
        if page is self.home_page:
            self.status.set('文件默认只在内存中读取。导出文件和二维码可能含有密码，请妥善保管。')
        elif page is self.catalog_page:
            self.status.set('勾选需要的网络，按空格切换选择。点击网络名称可查看详情。')
        elif page is self.source_page:
            self.status.set('不连接手机也可打开电脑上的备份。仅使用 USB 取回文件时才需要 ADB。')
        self.sync_steps()
        self.show_device_tools()

    def on_minimize(self, event):
        if event.widget is self.root:
            self.scan.conceal()
            if self.catalog:
                self.catalog.hide_password()

    def show_home(self):
        if self.busy:
            return
        if self.full_result:
            self.restore_full()
        self.tabs.select(self.home_page)

    def show_catalog(self):
        if self.busy or not self.records:
            return
        if self.full_result:
            self.restore_full()
        self.tabs.select(self.catalog_page)

    def start_transfer(self):
        if not self.busy and self.tabs.current is not self.target_page and self.catalog:
            self.catalog.migrate()

    def focus_query(self):
        if self.tabs.current is self.catalog_page and self.catalog:
            self.catalog.entry.focus_set()
            self.catalog.entry.select_range(0, 'end')

    def receive_drop(self, paths):
        if self.busy or self.root.grab_current():
            return
        if len(paths) != 1:
            self.status.set('请每次拖入一个备份文件或 WLAN 文件夹。其他备份可用「合并其他备份」追加。')
            return
        self.read(Path(paths[0]), preview=True)

    def file_menu(self, anchor=None):
        if self.busy:
            return
        items = [
            ('打开备份文件…     Ctrl+O', lambda: self.choose_input(preview=True)),
            ('打开 WLAN 文件夹…', self.choose_directory),
        ]
        if anchor and self.catalog and self.tabs.current is self.catalog_page:
            c = self.catalog
            items = [
                ('导出勾选的网络和二维码…', c.export_selected if c.checked else None),
                ('保存勾选的二维码 PDF…', c.make_pdf if c.checked else None),
                ('', None),
            ] + items
        if self.run_summary.get('preview') and not self.full_result:
            items.append((f'导出全部 {len(self.records)} 条…', self.export_preview))
        if self.run_path:
            items.extend([('打开本次输出目录', self.open_result), ('打开离线扫码清单', self.open_review)])
        items.extend(
            [('', None), ('归档原始文件…', self.archive_source), ('查看归档历史', self.show_archives)]
        )
        if self.records:
            items.extend([('', None), ('清空当前列表', self.clear_result)])
        popup(anchor or self.tools, items)

    def open_windows(self):
        options = [('打开 WLAN XML 文件夹…', self.choose_directory)]
        if os.name == 'nt':
            options.insert(0, ('读取本机保存的 Wi-Fi…', self.windows))
        popup(self.windows_anchor, options)

    def quick_help(self):
        if self.busy:
            return
        window = tk.Toplevel(self.root)
        window.title('使用帮助')
        window.transient(self.root)
        box = ttk.Frame(window, padding=24)
        box.pack(fill='both', expand=True)
        label(box, '迁移 Wi-Fi 的三个步骤', 15, True).pack(anchor='w', pady=(0, 8))
        for title, note in [
            ('1    导入备份', '选择文件或拖入工作台。没有备份时，可先用 8 条示例试一遍。'),
            ('2    勾选网络', 'Ctrl+F 搜索，Ctrl+A 选中当前列表，Esc 清空勾选。密码默认隐藏。'),
            ('3    用新手机扫码', '选择「手机扫码」后点显示二维码，用新手机的相机或 Wi-Fi 扫码功能读取。'),
            ('需要批量导入？', '在迁移页切换到 App 或导入助手。仅在需要 USB 连接时配置 ADB。'),
            (
                '关于隐私',
                '打开文件不会自动导出。读取 Windows 本机网络、归档或生成文件会在本地保存敏感数据。',
            ),
        ]:
            label(box, title, 11, True).pack(anchor='w', pady=(12, 4))
            label(box, note, color=MUTED, wraplength=460, justify='left').pack(anchor='w')
        ttk.Button(box, text='知道了', style='Primary.TButton', command=window.destroy).pack(
            anchor='e', pady=(20, 0)
        )
        window.bind('<Escape>', lambda _: window.destroy())
        window.grab_set()

    def device_picker(self, page, role):
        edge, box = card(page, (14, 10))
        edge.pack(fill='x', pady=(0, 10))
        row = ttk.Frame(box)
        row.pack(fill='x')
        label(
            row,
            '  旧手机' if role == 'source' else '  新手机',
            11,
            True,
            image=icon(row, 'phone', TEAL, 20),
            compound='left',
        ).pack(side='left', padx=(0, 13))
        combo = ttk.Combobox(row, state='readonly', width=12)
        combo.pack(side='left', fill='x', expand=True, padx=(0, 8))
        combo.set('请先查找设备')
        self.device_boxes[role] = combo
        self.device_labels[role] = {}
        self.action(row, '查找设备', lambda: self.refresh(role)).configure(style='Solid.TButton')
        self.action(row, '取消选择', lambda: self.device_ids[role].set('')).configure(style='White.TButton')
        self.adb_buttons[role] = self.action(row, '配置 ADB', self.configure_adb)

        def selected(_event):
            serial = self.device_labels[role].get(combo.get())
            if serial:
                self.device_ids[role].set(serial)
                self.check_role(role)

        combo.bind('<<ComboboxSelected>>', selected)
        self.note(box, variable=self.device_info[role])

    def build_devices(self):
        for role in self.device_ids:
            self.device_info[role].set(
                '用数据线连接手机，开启 USB 调试并在手机上允许连接。'
                if self.adb_path.get()
                else '尚未配置 ADB。点击右侧按钮选择已有工具或下载。'
            )
        self.refresh_adb_badges()

    def refresh_adb_badges(self):
        path = self.adb_path.get()
        failed = self.adb_checked == (path, None)
        text = 'ADB 异常' if failed else source_label(path)
        for button in self.adb_buttons.values():
            button.configure(
                text='  ' + text + '  ›',
                image=icon(button, 'usb', TEAL, 17),
                compound='left',
                style='Badge.TButton' if path and not failed else 'White.TButton',
                padding=(11, 8),
            )

    def show_device_tools(self):
        if self.tabs.current is not self.target_page:
            return
        needs_usb = self.current_route() != 'qr' or self.send_qr.get()
        if needs_usb and not self.device_panel.winfo_manager():
            self.device_panel.pack(before=self.target_box, fill='x')
        elif not needs_usb:
            self.device_panel.pack_forget()

    def build_source(self, page):
        head = self.page_heading(page, '从旧手机导入', '连接旧手机，或直接打开已经导出的备份文件。')
        self.action(head, '←   返回导入方式', self.show_home)
        self.device_picker(page, 'source')
        bar = ttk.Frame(page, style='Page.TFrame')
        bar.pack(fill='x', pady=(4, 10))
        edge, shell = card(page, (12, 6))
        edge.pack(fill='both', expand=True)
        self.source_routes = Deck(shell, self.source_changed)
        self.source_buttons = []
        for i, name in enumerate(('手机 App 导出', '传统 ADB 备份')):
            b = self.action(bar, name, lambda i=i: self.source_routes.select(i))
            self.source_buttons.append(b)
        self.source_routes.pack(fill='both', expand=True)
        phone, backup = (ScrollPage(self.source_routes, padding=(6, 3)) for _ in range(2))
        for frame in (phone, backup):
            self.source_routes.add(frame)
        phone, backup = phone.body, backup.body
        self.section(phone, '在旧手机上准备备份', '手机已导出 JSON 或 GZip？可以直接跳到最后一步。')
        row = self.step_line(
            phone, 1, '安装两款手机应用', '在旧手机上安装 Shizuku 和 WiFi Password Manager。'
        )
        self.app_links(row)
        row = self.step_line(phone, 2, '启动并授权', '在手机上允许 WiFi Password Manager 使用 Shizuku。')
        self.action(row, '启动 Shizuku', lambda: self.start_shizuku('source'), phone='source').configure(
            style='White.TButton'
        )
        row = self.step_line(phone, 3, '取回导出的备份', '在 App 内导出文件到手机的 Download 文件夹。')
        self.action(row, '打开电脑上的备份', lambda: self.choose_input(preview=True)).configure(
            style='White.TButton'
        )
        self.action(row, '从旧手机取回', self.pull_source, phone='source').configure(style='Solid.TButton')
        self.section(
            backup, '传统 Android 备份', '仅适用于仍允许 ADB Backup 的旧机。默认仅尝试获取 Wi-Fi 配置。'
        )
        row = self.step_line(backup, 1, '选择范围', '全量备份还会包含其他应用及共享存储文件。')
        toggle = ttk.Checkbutton(row, text='使用全量备份', variable=self.legacy)
        toggle.pack(side='right', padx=10)
        self.controls.append(toggle)
        row = self.step_line(backup, 2, '在手机上确认', '操作时请保持手机解锁，不要拔出数据线。')
        self.action(row, '开始备份', self.backup, phone='source').configure(style='Solid.TButton')
        self.source_routes.select(0)

    def step_line(self, parent, number, title, hint):
        tk.Frame(parent, bg='#E5EDEE', height=1).pack(fill='x', pady=(6, 0))
        row = ttk.Frame(parent, padding=(2, 10, 0, 5))
        row.pack(fill='x')
        number_label = label(row, f'{number:02}', 9, True, TEAL, MINT)
        number_label.configure(padx=8, pady=5)
        number_label.pack(side='left', anchor='n', padx=(0, 12))
        actions = ttk.Frame(row)
        actions.pack(side='right', padx=(8, 0))
        block = ttk.Frame(row)
        block.pack(side='left', fill='x', expand=True)
        label(block, title, 11, True).pack(anchor='w')
        desc = label(block, hint, 9, color=MUTED, justify='left', anchor='w', wraplength=290)
        desc.pack(fill='x', pady=(4, 0))
        block.bind('<Configure>', lambda e: desc.configure(wraplength=max(100, e.width - 2)))
        return actions

    def source_changed(self, page):
        for i, button in enumerate(self.source_buttons):
            button.configure(style='Picked.TButton' if self.source_routes.pages[i] is page else 'TButton')

    def section(self, parent, title, text):
        label(parent, title, 12, True).pack(anchor='w', pady=(4, 2))
        self.note(parent, text)

    def build_target(self, page):
        self.target_summary = tk.StringVar()
        head = self.page_heading(page, '迁移到新机', '', self.target_summary)
        self.restore_button = self.action(head, '←   改选网络', self.show_catalog)
        self.route_bar = tk.Frame(page, bg=BG)
        self.route_bar.pack(fill='x', pady=(0, 12))
        self.route_buttons = {}
        self.route_names = {}
        self.send_qr = tk.BooleanVar(value=False)
        self.device_panel = ttk.Frame(page, style='Page.TFrame')
        self.device_picker(self.device_panel, 'target')
        self.target_box, box = card(page, (14, 10))
        bottom = ttk.Frame(page, style='Page.TFrame')
        bottom.pack(side='bottom', fill='x', pady=(10, 0))
        self.target_box.pack(fill='both', expand=True)
        self.prepare_button = self.action(bottom, '生成本地文件…', self.prepare_files)
        self.prepare_button.pack_configure(side='right')
        self.results_button = self.action(bottom, '迁移报告', self.show_results)
        self.confirm_button = self.action(bottom, '记录核对结果', self.confirm_result)
        self.transfer_qr = self.action(bottom, '通过 USB 发送', self.toggle_send)
        self.routes = Deck(box, self.route_changed)
        self.routes.pack(fill='both', expand=True)
        for i, (key, name, symbol) in enumerate(
            [
                ('qr', '手机扫码', 'qr'),
                ('wpm', '手机 App', 'phone'),
                ('helper', '导入助手', 'shield'),
                ('adb', '电脑直连', 'desktop'),
            ]
        ):
            self.route_bar.columnconfigure(i, weight=1, uniform='route')
            frame = ttk.Frame(self.routes) if key == 'qr' else ScrollPage(self.routes)
            self.routes.add(frame)
            self.route_pages[key] = frame
            button = self.command(self.route_bar, name, lambda f=frame: self.routes.select(f))
            button.configure(compound='left', image=icon(page, symbol, TEAL, 23), padding=(5, 10))
            self.route_names[key] = name
            button.grid(row=0, column=i, sticky='ew', padx=(0 if i == 0 else 6, 0))
            self.route_buttons[key] = button
        scan = self.route_pages['qr']
        self.scan = ScanPanel(scan)
        self.scan.pack(fill='both', expand=True)
        self.usb_page = ScrollPage(scan)
        self.section(
            self.usb_page.body,
            '将二维码复制到新手机',
            '生成本地文件、连接新手机后，将二维码发送到手机相册。二维码包含密码，请妥善保管。',
        )
        usb_actions = ttk.Frame(self.usb_page.body)
        usb_actions.pack(fill='x')
        self.action(usb_actions, '复制二维码到手机', self.push, result=True, phone=True).configure(
            style='Primary.TButton'
        )

        manager = self.route_pages['wpm'].body
        self.section(
            manager,
            '用 WiFi Password Manager 批量导入',
            '转换生成的 JSON 请先少量试用，再到手机的 On-device 核对。',
        )
        self.app_links(self.step_line(manager, 1, '安装两款应用', '原生备份可直接在手机 App 中导入。'))
        row = self.step_line(manager, 2, '启动 Shizuku', '在手机上授权 WiFi Password Manager。')
        self.action(row, '启动 Shizuku', lambda: self.start_shizuku('target'), phone=True).configure(
            style='White.TButton'
        )
        row = self.step_line(
            manager, 3, '发送到手机', '生成本地文件后，将兼容 JSON 复制到手机的 Download 文件夹。'
        )
        self.action(row, '复制兼容 JSON', self.push_json, result=True, phone=True).configure(
            style='Solid.TButton'
        )
        helper = self.route_pages['helper'].body
        self.section(helper, '通过 Android 系统确认', '需要 Android 11 或更新版本。每批最多确认 5 条网络。')
        row = self.step_line(helper, 1, '安装导入助手', '请使用可信的项目助手 APK 文件。')
        self.action(row, '安装助手 APK', self.install_helper, phone=True).configure(style='White.TButton')
        row = self.step_line(helper, 2, '复制并导入文件', '在手机助手中选择 Download 文件夹里的 JSON。')
        self.action(row, '复制 JSON', self.push_json, result=True, phone=True).configure(
            style='White.TButton'
        )
        self.action(row, '打开助手', self.launch_helper, phone=True).configure(style='Solid.TButton')
        row = self.step_line(helper, 3, '检查导入结果', '将手机保存的结果报告传回电脑，再读入核对。')
        self.action(row, '读入结果…', self.read_helper_result, result=True).configure(style='White.TButton')
        direct = self.route_pages['adb'].body
        label(direct, '电脑直连  ·  实验性', 12, True).pack(anchor='w', pady=(4, 6))
        hint = label(
            direct,
            textvariable=self.save_plan,
            bg='#ECF8F5',
            color=TEAL,
            justify='left',
            anchor='w',
            wraplength=590,
        )
        hint.configure(padx=12, pady=7)
        hint.pack(fill='x', pady=(0, 5))
        row = self.step_line(direct, 1, '检测手机兼容性', '只读预览，不会向手机写入网络。')
        self.action(row, '检测并预览', self.dry_run, result=True, phone=True).configure(
            style='White.TButton'
        )
        row = self.step_line(direct, 2, '先试存一条', '请在新手机的系统 Wi-Fi 列表中确认试存结果。')
        trial = self.action(row, '试存一条', lambda: self.apply_import(1), result=True, phone=True)
        trial.configure(style='White.TButton')
        row = self.step_line(direct, 3, '核对后批量保存', 'IP、DNS、代理、证书和 MAC 策略需另行核对。')
        batch = self.action(row, '批量保存', lambda: self.apply_import(None), result=True, phone=True)
        batch.configure(style='Solid.TButton')
        self.write_controls = [trial, batch]
        self.routes.select(scan)

    def toggle_send(self):
        self.send_qr.set(not self.send_qr.get())
        self.route_changed(self.routes.current)

    def route_changed(self, page):
        for key, b in self.route_buttons.items():
            b.configure(style='Picked.TButton' if page == self.route_pages[key] else 'TButton')
        if self.current_route() == 'qr':
            if not self.transfer_qr.winfo_manager():
                self.transfer_qr.pack(side='left')
        else:
            self.scan.conceal()
            self.send_qr.set(False)
            self.transfer_qr.pack_forget()
        if self.send_qr.get():
            self.scan.pack_forget()
            self.usb_page.pack(fill='both', expand=True)
        else:
            self.usb_page.pack_forget()
            self.scan.pack(fill='both', expand=True)
        self.show_device_tools()
        self.target_feedback()

    def target_feedback(self):
        if self.tabs.current is not self.target_page or not self.records:
            return
        route = self.current_route()
        qr = self.run_summary.get('qr_ready', 0)
        apps = self.run_summary.get('app_format_candidates', 0)
        notes = {
            'qr': f'免连线 · {qr} 条',
            'wpm': f'批量 · {apps} 条',
            'helper': 'Android 11+',
            'adb': '实验性',
        }
        for key, b in self.route_buttons.items():
            name = self.route_names[key]
            compact = self.small or self.root.winfo_fpixels('1i') > 116
            if not compact:
                name += '\n' + notes[key]
            b.configure(text='  ' + name.replace('\n', '\n  '), padding=(6, 9))
        self.target_summary.set(
            f'已选 {len(self.records)} 条网络    ·    可扫码 {qr} 条    ·    App 候选 {apps} 条'
        )
        self.transfer_qr.configure(text='返回扫码' if self.send_qr.get() else '通过 USB 发送')
        if self.run_path:
            self.prepare_button.configure(text='打开输出目录', style='TButton', command=self.open_result)

        else:
            self.prepare_button.configure(
                text='生成本地文件…',
                command=self.prepare_files,
                style='TButton' if route == 'qr' and not self.send_qr.get() else 'Primary.TButton',
            )
        if not self.ready_to_save:
            self.save_plan.set(
                '先生成本地文件，再选择新手机进行检测。'
                if not self.run_path
                else (
                    '请先查找并选择新手机。'
                    if not self.device_ids['target'].get()
                    else '可以开始只读检测。'
                )
            )
        if not self.busy:
            if route == 'qr' and not self.send_qr.get():
                self.status.set('扫码无需数据线。请在新手机的已保存网络中核对，切换页面后二维码会隐藏。')
            elif not self.run_path:
                self.status.set('请先生成本地文件，再连接手机操作。生成文件不会向手机写入数据。')
            else:
                self.status.set('请在手机上确认是否已保存。复制文件或提交命令不能证明网络可用。')
