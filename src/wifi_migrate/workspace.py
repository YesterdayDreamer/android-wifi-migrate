"""Navigation and context-sensitive surfaces for the desktop workbench."""

import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from . import __version__
from .home import build_home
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
        self.steps = []
        for i, command in enumerate([self.show_home, self.show_catalog, self.start_transfer]):
            b = ttk.Button(self.nav, style='Nav.TButton', command=command, cursor='hand2')
            self.steps.append(b)
        self.rail_info = tk.Frame(self.nav, bg=NAV)
        label(self.rail_info, '本次任务', 9, True, '#94B9BE', NAV).pack(anchor='w')
        self.rail_summary = label(self.rail_info, '尚未导入', 9, False, '#E4F7F7', NAV, justify='left')
        self.rail_summary.pack(anchor='w', pady=(8, 16))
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
            for b in (self.help, self.tools):
                b.configure(text='', padding=9)
                b.pack(side='right', padx=4)
        else:
            self.nav.configure(width=self.nav_width)
            self.nav.grid(row=1, column=0, sticky='ns')
            self.name.pack(side='left', padx=(10, 0))
            self.brand.pack(anchor='w', padx=17, pady=(27, 46))
            for b in self.steps:
                b.pack(fill='x', padx=14, pady=4)
            for b, text in ((self.help, '   使用帮助'), (self.tools, '   文件与归档')):
                b.configure(text=text, padding=(12, 10))
                b.pack(side='bottom', fill='x', padx=14, pady=(0, 18 if b is self.help else 4))
            self.rail_info.pack(side='bottom', anchor='w', padx=25, pady=10)
        self.sync_steps()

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
            b.configure(
                text=f'0{i+1}    {titles[i]}',
                style='Current.TButton' if selected == i else 'Nav.TButton',
                padding=(12, 8 if self.small else 14),
            )
            b.state(['disabled' if blocked else '!disabled'])
        if not count:
            self.rail_summary.configure(text='等待导入备份')
        else:
            self.rail_summary.configure(text=f'网络总数    {count}\n已勾选        {self.selection_count}')
        for button in (self.tools, self.help):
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
            self.status.set('请在旧手机开启 USB 调试，并允许此电脑连接。')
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
        if self.catalog and self.tabs.current is self.catalog_page:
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
        edge, box = card(page, (12, 9))
        edge.pack(fill='x', pady=(0, 10))
        row = ttk.Frame(box)
        row.pack(fill='x')
        label(row, '旧手机' if role == 'source' else '新手机', 10, True).pack(side='left', padx=(0, 10))
        combo = ttk.Combobox(row, state='readonly', width=12)
        combo.pack(side='left', fill='x', expand=True, padx=(0, 8))
        self.device_boxes[role] = combo
        self.device_labels[role] = {}
        self.action(row, '查找设备', lambda: self.refresh(role))
        self.action(row, '取消选择', lambda: self.device_ids[role].set(''))
        btn = self.action(
            row,
            '配置 ADB  ▾',
            lambda: popup(
                btn, [('选择本地 ADB…', self.choose_adb), ('从 Google 下载…', self.download_adb)]
            ),
        )

        def selected(_event):
            self.device_ids[role].set(self.device_labels[role][combo.get()])
            self.check_role(role)

        combo.bind('<<ComboboxSelected>>', selected)
        self.note(box, variable=self.device_info[role])

    def build_devices(self):
        self.runtime_label = ttk.Label(self.main, text=self.runtime_message())
        for role in self.device_ids:
            if not self.adb_path.get():
                self.device_info[role].set('连接手机需要 ADB，请先点「配置 ADB」选择已有工具或下载。')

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
        self.source_routes = Deck(page, self.source_changed)
        self.source_buttons = []
        for i, name in enumerate(('手机 App 导出', '传统 ADB 备份')):
            b = self.action(bar, name, lambda i=i: self.source_routes.select(i))
            self.source_buttons.append(b)
        self.source_routes.pack(fill='both', expand=True)
        phone, backup = (ScrollPage(self.source_routes, padding=(15, 5)) for _ in range(2))
        for frame in (phone, backup):
            self.source_routes.add(frame)
        phone, backup = phone.body, backup.body
        self.section(
            phone,
            '1    在旧手机上准备应用',
            '安装 Shizuku 和 WiFi Password Manager，在手机上启动 Shizuku 并授权。',
        )
        row = ttk.Frame(phone)
        row.pack(fill='x')
        self.app_links(row)
        self.action(row, '通过 USB 启动 Shizuku', lambda: self.start_shizuku('source'), phone='source')
        self.section(
            phone, '2    导出并读取备份', '用 WiFi Password Manager 导出 JSON 或 GZip 到 Download 文件夹。'
        )
        row = ttk.Frame(phone)
        row.pack(fill='x')
        self.action(row, '从旧手机取回文件', self.pull_source, phone='source').configure(
            style='Primary.TButton'
        )
        self.action(row, '打开电脑上的备份', lambda: self.choose_input(preview=True))
        self.section(
            backup,
            '尝试传统 Android 备份',
            '仅适用于允许 ADB Backup 的旧机。检查 USB 调试授权并在手机上确认备份。',
        )
        toggle = ttk.Checkbutton(
            backup, text='全量备份，包含其他应用和共享存储中的文件', variable=self.legacy
        )
        toggle.pack(anchor='w', pady=10)
        self.controls.append(toggle)
        self.action(backup, '开始备份', self.backup, phone='source').configure(style='Primary.TButton')
        self.source_routes.select(0)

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
            button.configure(compound='left', image=icon(page, symbol, TEAL, 21), padding=(6, 12))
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
            '安装两个应用，启动 Shizuku 并授权。原生备份可直接导入。转换生成的 JSON 请先少量试用，在 On-device 中核对。',
        )
        row = ttk.Frame(manager)
        row.pack(fill='x', pady=6)
        self.app_links(row)
        row = ttk.Frame(manager)
        row.pack(fill='x')
        self.action(row, '1   启动 Shizuku', lambda: self.start_shizuku('target'), phone=True)
        self.action(row, '2   复制兼容 JSON', self.push_json, result=True, phone=True).configure(
            style='Primary.TButton'
        )
        helper = self.route_pages['helper'].body
        self.section(
            helper,
            '通过 Android 系统确认',
            '适用于 Android 11 及以上。在手机助手中选择 Download 里的 JSON，每批最多确认 5 条。完成后可导入结果报告。',
        )
        row = ttk.Frame(helper)
        row.pack(fill='x', pady=8)
        self.action(row, '1   安装助手 APK', self.install_helper, phone=True)
        self.action(row, '2   复制 JSON', self.push_json, result=True, phone=True)
        self.action(row, '3   打开助手', self.launch_helper, phone=True)
        self.action(row, '读入结果…', self.read_helper_result, result=True)
        direct = self.route_pages['adb'].body
        self.section(
            direct, '电脑直连  ·  实验性', '仅迁移基本网络设置。IP、DNS、代理、证书和 MAC 策略需另行核对。'
        )
        row = ttk.Frame(direct)
        row.pack(fill='x', pady=(4, 9))
        self.action(row, '1   检测并预览', self.dry_run, result=True, phone=True)
        self.write_controls = [
            self.action(row, '2   试存一条', lambda: self.apply_import(1), result=True, phone=True),
            self.action(
                row, '3   核对后批量保存', lambda: self.apply_import(None), result=True, phone=True
            ),
        ]
        self.note(direct, variable=self.save_plan)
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
        self.target_summary.set(
            f'已选 {len(self.records)} 条网络    ·    可扫码 {qr} 条    ·    可用 App {apps} 条'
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
