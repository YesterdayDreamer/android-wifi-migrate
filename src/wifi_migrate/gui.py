"""Small desktop workbench: phone actions happen only after an explicit click."""

from __future__ import annotations
import os
import json
import hashlib
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import webbrowser
from collections import Counter
from .adb import Adb, import_records, import_report_path
from datetime import datetime, timezone
from .adb_runtime import PROJECT, OFFICIAL_PAGE, discover, install_platform_tools, remember
from .migration import ROUTE_LABELS, helper_results, recommend, record_event
from .archive import encrypted
from .workflow import new_run, convert_run, log_failure, windows_run, preview_run
from .catalog_ui import build_catalog
from .formats import load
from .core import normalize
from .outputs import export_run
from .vault import archive_file, archive_history, file_digest, verify_archive
from .errors import MigrationError

SHIZUKU_DOWNLOAD = 'https://github.com/RikkaApps/Shizuku/releases'
WPM_DOWNLOAD = 'https://github.com/Khh-vu/wifi-password-manager/releases'


from .skin import style_workbench
from .workspace import Workspace
from . import results_ui


class Workbench(Workspace):
    def __init__(self, root):
        self.root, self.events, self.busy = root, queue.Queue(), False
        self.run_path = None
        self.source_path = None
        self.ready_to_save = False
        self.trial_visible = False
        self.full_result = None
        self.controls = []
        self.result_controls = []
        self.phone_controls = {}
        self.capabilities = {}
        self.run_summary = {}
        self.route_pages = {}
        self.download_cancel = None
        self.records = None
        style_workbench(root)
        root.report_callback_exception = self.callback_error
        self.adb_path = tk.StringVar(value=str(discover() or ""))
        self.device_ids = {role: tk.StringVar() for role in ("source", "target")}
        self.device_info = {role: tk.StringVar(value="尚未选择设备。") for role in self.device_ids}
        self.device_boxes = {}
        self.device_labels = {}
        self.recommendation = tk.StringVar(value="已有二维码可直接扫码；连接新机后可检测批量导入方式。")
        self.legacy = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value='先选择已有资料，或连接旧手机备份。')
        self.summary = tk.StringVar(value='尚未读取资料。')
        self.save_plan = tk.StringVar(value='请先检测所选新手机。')
        self.poll_id = None
        self.cached_selection = None
        self.migration_events = []
        self.build_shell()
        self.adb_path.trace_add('write', self.invalidate_devices)
        for role, variable in self.device_ids.items():
            variable.trace_add('write', lambda *_args, role=role: self.device_changed(role))
        self.update_controls()
        root.protocol('WM_DELETE_WINDOW', self.close)

    def note(self, parent, text='', *, variable=None):
        label = ttk.Label(
            parent, text=text, textvariable=variable, wraplength=630, justify='left', style='Note.TLabel'
        )
        label.pack(fill='x', pady=(4, 5))
        label.bind('<Configure>', lambda e: label.configure(wraplength=max(240, e.width - 4)))

    def command(self, parent, text, command, *, result=False, phone=False):
        button = ttk.Button(parent, text=text, command=command, cursor='hand2')
        self.controls.append(button)
        if result:
            self.result_controls.append(button)
        if phone:
            self.phone_controls[button] = 'target' if phone is True else phone
        return button

    def action(self, parent, text, command, **kwargs):
        button = self.command(parent, text, command, **kwargs)
        button.pack(side='left', padx=(0, 6), pady=2)
        return button

    def runtime_message(self):
        return 'ADB 已就绪' if self.adb_path.get() else '连接手机前需要配置 ADB'

    def app_links(self, row):
        self.action(row, '下载 Shizuku', lambda: webbrowser.open(SHIZUKU_DOWNLOAD))
        self.action(row, '下载 WiFi Password Manager', lambda: webbrowser.open(WPM_DOWNLOAD))

    def start_shizuku(self, role):
        serial = self.device_ids[role].get()
        adb = self.adb()

        def work():
            message = adb.start_shizuku(serial)
            try:
                adb.open_shizuku(serial)
            except MigrationError as error:
                return message + ' ' + str(error)
            return '已在所选手机启动服务并打开 Shizuku。接下来打开 WiFi Password Manager 并授权。'

        def done(message):
            self.device_info[role].set(message)
            self.status.set(message)

        self.task(f'正在启动并打开 Shizuku（{serial}）…', work, done)

    def current_route(self):
        return next(route for route, page in self.route_pages.items() if str(page) == self.routes.select())

    def select_route(self, route, reason):
        self.routes.select(self.route_pages[route])
        self.recommendation.set(f'{ROUTE_LABELS[route]} · {reason}')

    def suggest_route(self):
        if not self.run_summary:
            self.select_route('qr', '读取来源备份后将按目标能力推荐。')
            return
        route, reason = recommend(
            self.capabilities.get('target', {}),
            self.run_summary.get('app_records', self.run_summary.get('app_format_candidates', 0)),
            self.run_summary.get('qr_written', self.run_summary.get('qr_ready', 0)),
        )
        self.select_route(route, reason)

    def open_guide(self):
        self.open_path(PROJECT / 'docs/toolkit.md')

    def reset_plan(self, *_):
        self.ready_to_save = False
        self.trial_visible = False
        self.save_plan.set('请先检测所选新手机。')
        self.update_controls()

    def update_controls(self, *_):
        for control in self.controls:
            blocked = (
                self.busy
                or (control in (self.clear_button, self.merge_button) and self.records is None)
                or (control is self.export_all_button and not self.run_summary.get('preview'))
                or (control in self.result_controls and self.run_path is None)
                or (
                    control in self.phone_controls
                    and not self.device_ids[self.phone_controls[control]].get()
                )
                or (self.phone_controls.get(control) == 'target' and self.same_device())
                or (control in self.write_controls and not self.ready_to_save)
                or (control is self.write_controls[-1] and not self.trial_visible)
                or (control is self.restore_button and self.full_result is None)
            )
            if control.instate(['disabled']) != blocked:
                control.state(['disabled' if blocked else '!disabled'])
        self.sync_steps()
        for box in self.device_boxes.values():
            box.state(['disabled' if self.busy else '!disabled'])

    def same_device(self):
        source = self.device_ids['source'].get()
        return bool(source and source == self.device_ids['target'].get())

    def device_changed(self, role):
        serial = self.device_ids[role].get()
        self.device_boxes[role].set(
            next((label for label, value in self.device_labels[role].items() if value == serial), serial)
        )
        self.capabilities.pop(role, None)
        self.device_info[role].set('待检查。' if self.device_ids[role].get() else '尚未选择设备。')
        if role == 'target':
            self.reset_plan()
        if self.same_device():
            self.reset_plan()
            self.device_info['target'].set('目标与旧机相同，请另选新手机。')
        elif role == 'source' and self.device_info['target'].get().startswith('目标与旧机相同'):
            self.device_info['target'].set('请重新检测新手机。')
        self.update_controls()
        self.target_feedback()

    def invalidate_devices(self, *_):
        for role, box in self.device_boxes.items():
            box['values'] = ()
            self.device_labels[role].clear()
            self.device_ids[role].set('')
        self.runtime_label.configure(text=self.runtime_message())
        self.status.set('ADB 已更改，请在旧机或新机页面查找设备。')

    def callback_error(self, kind, value, trace):
        text = str(value) if isinstance(value, MigrationError) else '操作未完成，请检查当前选择和运行环境。'
        self.status.set(text)
        messagebox.showerror('未完成', text, parent=self.root)

    def close(self):
        if self.busy:
            messagebox.showinfo(
                '当前步骤仍在进行', '请先在手机确认或等待当前操作完成，再关闭窗口。', parent=self.root
            )
        else:
            if self.poll_id is not None:
                self.root.after_cancel(self.poll_id)
            self.root.destroy()

    def choose_adb(self):
        path = filedialog.askopenfilename(title='选择完整 Platform Tools 目录中的 adb')
        if path:
            self.task('正在检查 ADB…', lambda: remember(path), self.runtime_ready)

    def download_adb(self):
        choice = messagebox.askyesnocancel(
            '从 Google 下载 Platform Tools',
            '是：从 Google 下载至本机工具目录，使用即须遵守 Android SDK 条款。\n'
            '否：先打开 Google 下载页和条款。\n取消：返回。',
            parent=self.root,
        )
        if choice is False:
            webbrowser.open(OFFICIAL_PAGE)
        elif choice is True:
            cancel = self.download_cancel = threading.Event()
            self.cancel_download_button.pack(side='right')

            def progress(size, total):
                if cancel.is_set():
                    raise MigrationError('已取消下载。')
                self.events.put(('progress', (size, total), None))

            self.task(
                '正在下载官方 Platform Tools…', lambda: install_platform_tools(progress), self.runtime_ready
            )

    def cancel_download(self):
        if self.download_cancel is not None:
            self.download_cancel.set()
            self.cancel_download_button.pack_forget()

    def runtime_ready(self, result):
        path, version = result
        self.adb_path.set(str(path))
        self.status.set(version + '。现在可以查找设备。')

    def adb(self):
        return Adb(self.adb_path.get().strip() or None)

    def task(self, message, work, done=None):
        if self.busy:
            return
        self.busy = True
        self.update_controls()
        self.status.set(message)
        self.progress.pack(fill='x', side='bottom', before=self.status_line)
        self.progress.start(40)

        def worker():
            try:
                result = work()
                self.events.put(('done', result, done))
            except Exception as error:
                log_failure('desktop', error)
                text = (
                    str(error)
                    if isinstance(error, MigrationError)
                    else '操作未完成，请检查输入格式、连接与运行环境。'
                )
                self.events.put(('error', text, None))

        threading.Thread(target=worker, daemon=True).start()
        if self.poll_id is None:
            self.poll_id = self.root.after(20, self.poll)

    def poll(self):
        self.poll_id = None
        latest = None
        try:
            while True:
                kind, result, callback = self.events.get_nowait()
                if kind != 'progress':
                    break
                latest = result
        except queue.Empty:
            if latest is not None:
                size, total = latest
                tail = f' / {total / 1048576:.1f} MB' if total else ''
                self.status.set(f'下载 Platform Tools：{size / 1048576:.1f} MB{tail}')
            if self.busy:
                self.poll_id = self.root.after(45, self.poll)
            return
        self.busy = False
        self.progress.stop()
        self.progress.pack_forget()
        self.download_cancel = None
        self.cancel_download_button.pack_forget()
        self.update_controls()
        if kind == 'error':
            self.status.set(result)
            messagebox.showerror('未完成', result, parent=self.root)
        elif callback:
            self.status.set('步骤完成。')
            callback(result)
        else:
            if result.get('mode') == 'dry-run':
                self.ready_to_save = result['ready'] > 0
                text = (
                    f"预览：{result['ready']} 条可尝试，{result['skipped']} 条需要其他方式。没有写入手机。"
                )
                if result.get('capabilities', {}).get('add_network_advertised') is False:
                    text += ' 未从该手机的帮助中识别到 ADB 保存命令。'
                reasons = result.get('skip_reasons', {})
                names = {
                    'unsupported_security': '认证类型不支持',
                    'hidden_flag_unverified': '隐藏网络选项未识别',
                    'autojoin_flag_unverified': '自动加入选项未识别',
                    'missing_or_masked_key': '密钥缺失',
                    'command_or_security_not_advertised': '命令或该认证类型未声明',
                    'conflicting_same_ssid_requires_selection': '同名配置冲突',
                }
                if reasons:
                    text += '\n跳过原因：' + '，'.join(
                        f'{names.get(reason, reason)} {count} 条' for reason, count in reasons.items()
                    )
                if result.get('wpa2_compatibility_only'):
                    text += f"\n其中 {result['wpa2_compatibility_only']} 条过渡网络只会提交 WPA2 兼容项。"
                self.save_plan.set(text if self.ready_to_save else text + ' 可切换系统扫码或 Shizuku。')
                self.status.set(text)
                self.update_controls()
            elif result.get('mode') == 'apply':
                report = import_report_path(self.run_path, self.device_ids['target'].get())
                data = json.loads(report.read_text(encoding='utf-8'))['results'] if report.is_file() else {}
                details = {
                    'counts': {key: value for key, value in result.items() if type(value) is int},
                    'rows': [{'id': key, 'state': item['status']} for key, item in data.items()],
                }
                self.log_migration('adb', 'SUBMITTED', 'adb_command_and_list_check', details=details)
                self.status.set(
                    f"已处理 {result['processed']} 条：列表可见 {result['saved_list_visible']}，尚未确认 {result['save_acknowledged_unverified']}，失败 {result['failed']}，跳过 {result['skipped']}。仍需在手机核对密码和联网。"
                )
            elif 'copied' in result:
                self.status.set(
                    f"已复制 {result['copied']} 张二维码到手机的 WiFiMigrate 图片目录，请在相册或扫码入口检查。"
                )
            else:
                self.status.set('操作已完成，请检查结果。')

    def refresh(self, role='target'):
        variable = self.device_ids[role]
        previous = variable.get()
        if not self.adb_path.get():
            self.status.set('ADB 未配置。请先选择本地 ADB 或从 Google 下载。')
            return
        adb = self.adb()

        def done(rows):
            ready = [row['serial'] for row in rows if row['state'] == 'device']
            self.device_labels[role] = {
                f"{row.get('model') or '型号未知'} · {row.get('transport') or '连接方式未知'} · {row['serial']}": row[
                    'serial'
                ]
                for row in rows
                if row['state'] == 'device'
            }
            self.device_boxes[role]['values'] = tuple(self.device_labels[role])
            other = self.device_ids['source' if role == 'target' else 'target'].get()
            candidates = [serial for serial in ready if serial != other]
            variable.set(
                previous if previous in candidates else candidates[0] if len(candidates) == 1 else ''
            )
            if variable.get():
                self.check_role(role, rows)
            elif role == 'target' and len(ready) == 1 and ready[0] == other:
                self.status.set('唯一在线设备仍标为旧机。换接新机，或在旧机页清除选择后重新查找。')
            elif ready:
                self.status.set('请从列表明确选择设备，旧机和新机需分开。')
            else:
                unapproved = sum(row['state'] == 'unauthorized' for row in rows)
                offline = sum(row['state'] == 'offline' for row in rows)
                self.status.set(
                    f'没有已授权设备（待授权 {unapproved}，离线 {offline}）。请检查 USB 调试和手机授权。'
                )

        self.task('正在查找已授权设备…', adb.devices, done)

    def check_role(self, role, rows=()):
        serial = self.device_ids[role].get()
        if not serial or self.same_device():
            return
        adb = self.adb()

        def work():
            devices = rows or adb.devices()
            device = next((item for item in devices if item['serial'] == serial), {})
            return {**device, **adb.migration_status(serial)}

        def done(info):
            self.capabilities[role] = info
            model = info.get('model') or '型号未知'
            release = info.get('android_release') or '未知'
            transport = info.get('transport') or '未识别'
            text = f'{model} · Android {release} · {transport} · ADB 已授权'
            if info.get('wpm_installed') and info.get('shizuku_server_visible'):
                text += ' · 已检测到 App 和 Shizuku，权限在手机确认'
            elif role == 'source':
                if info.get('shizuku_package_visible'):
                    text += ' · 请在旧机检查 Shizuku，USB 也可启动'
                else:
                    text += ' · 可安装手机端工具，或尝试旧式备份'
            other = self.capabilities.get('source' if role == 'target' else 'target', {})
            if info.get('model') and info.get('model') == other.get('model'):
                text += ' · 两个角色型号相同，请核对是否为同一手机的 USB 与无线连接。'
            self.device_info[role].set(text)
            if role == 'target':
                route, reason = recommend(
                    info,
                    self.run_summary.get('app_format_candidates', 0),
                    self.run_summary.get('qr_ready', 0),
                )
                self.status.set(f'建议使用{ROUTE_LABELS[route]}。{reason}')

        self.task('正在只读检查所选设备…', work, done)

    def choose_input(self, *, preview=True):
        if self.busy:
            return
        path = filedialog.askopenfilename(
            parent=self.root,
            title='选择 Wi-Fi 备份文件',
            filetypes=[
                ('支持的备份和配置', '*.xml *.data *.json *.csv *.gz *.gzip *.adb *.ab *.tar'),
                ('所有文件', '*.*'),
            ],
        )
        if path:
            self.read(Path(path), preview=preview)

    def choose_directory(self):
        if self.busy:
            return
        path = filedialog.askdirectory(title='选择 Windows 明文 WLAN XML 目录')
        if path:
            self.read(Path(path), preview=True)

    def clear_result(self):
        if self.busy:
            return
        self.scan_keys = None
        self.scan.load([])
        self.catalog = None
        self.cached_selection = None
        self.migration_events = []
        self.selection_count = 0
        self.run_path = self.records = None
        self.run_summary = {}
        self.source_path = None
        self.full_result = None
        self.summary.set('当前没有网络。已导出的文件保留在 runs 目录。')
        self.status.set('文件默认只在内存中读取。导出文件和二维码可能含有密码，请妥善保管。')
        self.send_qr.set(False)
        for child in self.catalog_body.winfo_children():
            child.destroy()
        self.tabs.select(self.home_page)
        self.reset_plan()

    def read(self, path, *, preview=False):
        if self.busy:
            return
        password = None
        try:
            needs_password = path.is_file() and encrypted(path)
        except Exception:
            needs_password = False
        if needs_password:
            password = simpledialog.askstring(
                '备份密码', '输入备份时设置的密码（不会保存）：', show='*', parent=self.root
            )
            if password is None:
                return
        if not preview:
            self.clear_result()

        def loaded(result):
            self.full_result = None
            self.source_path = path
            self.read_done(result)

        if preview:
            self.task('正在读取备份，仅在内存中预览…', lambda: preview_run(path, password), loaded)
        else:
            output = new_run()
            self.task('正在读取、校验并生成本地结果…', lambda: convert_run(path, output, password), loaded)

    def export_preview(self):
        if self.busy or not self.run_summary.get('preview'):
            return
        records, info = self.records, self.run_summary
        if not messagebox.askyesno(
            '导出全部网络',
            f'将生成全部 {len(records)} 条网络的本地文件，包含密码和二维码。只需部分网络时，请用「导出所选」。',
            parent=self.root,
        ):
            return
        output = new_run()

        def work():
            return (
                records,
                output,
                export_run(records, output, info['source_content_sha256'], info['source_kind']),
            )

        def exported(result):
            self.records, self.run_path, self.run_summary = result
            self.catalog_summary()
            self.update_controls()
            self.status.set(self.run_summary.get('qr_warning') or '已导出全部网络，原有勾选和筛选已保留。')

        self.task('正在生成本地文件…', work, exported)

    def read_done(self, result):
        self.records, self.run_path, summary = result
        self.run_summary = summary
        self.full_result = self.cached_selection = None
        self.migration_events = []
        self.scan_keys = None
        self.scan.load([])
        self.catalog = None
        self.selection_count = 0
        for child in self.catalog_body.winfo_children():
            child.destroy()
        self.catalog = build_catalog(self, self.catalog_body)
        self.catalog_summary()
        self.reset_plan()
        self.tabs.select(self.catalog_page)
        if self.run_path:
            self.status.set('文件已保存在本机。点击「导出与管理」可打开输出目录。')
        elif self.catalog.index.same_names:
            self.status.set('发现同名网络。点击「同名」逐条检查密码和认证方式。')
        else:
            self.status.set('点击左上角的复选框全选。点击网络名称查看详情，Ctrl+F 可搜索。')
        if summary.get('qr_warning'):
            self.status.set(summary['qr_warning'])

    def catalog_summary(self):
        n = len(self.records)
        qr = self.run_summary.get('qr_ready', 0)
        kind = '内存预览' if self.run_path is None else '已生成本地文件'
        self.summary.set(f'{kind}    ·    共 {n} 条网络    ·    可扫码 {qr} 条')

    def use_subset(self, rows, output, summary):
        if self.full_result is None:
            self.full_result = self.records, self.run_path, self.run_summary
        self.records, self.run_path, self.run_summary = rows, output, summary
        self.send_qr.set(False)
        keys = tuple(r['id'] for r in rows)
        if getattr(self, 'scan_keys', None) != keys:
            self.scan_keys = keys
            self.migration_events = []
            self.scan.load(rows)
        self.reset_plan()
        self.suggest_route()
        self.route_changed(self.routes.current)
        self.tabs.select(self.target_page)
        self.target_feedback()

    def transfer_rows(self, rows):
        from .core import summarize

        if not rows or self.busy:
            return
        keys = tuple(r['id'] for r in rows)
        if self.cached_selection and self.cached_selection[0] == keys:
            _, output, summary = self.cached_selection
            self.use_subset(rows, output, summary)
            return
        if len(rows) == len(self.records):
            self.use_subset(rows, self.run_path, self.run_summary)
            return
        source = self.run_summary['source_content_sha256']
        digest = hashlib.sha256((source + ':' + ','.join(sorted(keys))).encode()).hexdigest()
        summary = dict(summarize(rows), preview=True, source_content_sha256=digest, source_kind='selected')
        self.use_subset(rows, None, summary)

    def prepare_files(self):
        if self.busy or not self.full_result or self.run_path:
            return
        rows, info = self.records, self.run_summary
        if not messagebox.askyesno(
            '生成本地文件',
            f'将为所选 {len(rows)} 条网络生成含密码的 JSON、CSV、二维码和离线扫码清单，保存在本机 runs 文件夹。继续？',
            parent=self.root,
        ):
            return
        folder = new_run()

        def done(summary):
            self.run_path, self.run_summary = folder, summary
            if len(rows) == len(self.full_result[0]):
                self.full_result = rows, folder, summary
            self.update_controls()
            self.target_feedback()
            self.status.set(summary.get('qr_warning') or '本地文件已生成。可打开输出目录，或继续连接手机。')

        self.task(
            '正在生成所选网络的本地文件…',
            lambda: export_run(rows, folder, info['source_content_sha256'], info['source_kind']),
            done,
        )

    def restore_full(self):
        if self.full_result is not None:
            self.cached_selection = (tuple(r['id'] for r in self.records), self.run_path, self.run_summary)
            self.records, self.run_path, self.run_summary = self.full_result
            self.full_result = None
            self.selection_count = len(self.catalog.checked) if self.catalog else 0
            self.catalog_summary()
            self.reset_plan()
            self.tabs.select(self.catalog_page)

    def merge_file(self):
        name = filedialog.askopenfilename(title='选择要追加的未加密备份或配置')
        if not name:
            return
        original = self.full_result or (self.records, self.run_path, self.run_summary)
        records, run, summary = original

        def work():
            extra, digest, kind = load(name)
            combined = normalize([*records, *[{'source': kind, **row} for row in extra]])
            source = hashlib.sha256((summary['source_content_sha256'] + digest).encode()).hexdigest()
            if summary.get('preview'):
                from .core import summarize

                return (
                    combined,
                    None,
                    dict(
                        summarize(combined),
                        preview=True,
                        source_content_sha256=source,
                        source_kind='merged',
                    ),
                )
            output = new_run()
            return combined, output, export_run(combined, output, source, 'merged')

        def done(result):
            self.source_path = None
            self.full_result = None
            self.read_done(result)

        self.task('正在合并记录，将保留同名和冲突条目…', work, done)

    def backup(self):
        if self.busy:
            return
        serial, legacy, adb = self.device_ids['source'].get(), self.legacy.get(), self.adb()
        self.clear_result()
        output = new_run() / 'phone.adb'
        self.task(
            '请在旧手机确认备份；完成后将检查并转换 WiFi 数据…',
            lambda: adb.backup(serial, output, legacy),
            lambda path: self.read(path, preview=True),
        )

    def windows(self):
        if self.busy or not messagebox.askyesno(
            '读取本机 WiFi', '将在本地导出当前电脑的已保存网络及可读取的明文密钥，继续？', parent=self.root
        ):
            return
        self.clear_result()
        output = new_run()
        self.task('正在读取 Windows 配置…', lambda: windows_run(output), self.read_done)

    def require_result(self):
        if not self.run_path or self.records is None:
            messagebox.showinfo('先读取资料', '请先在第一个页面读取备份或配置。', parent=self.root)
            return False
        return not self.busy

    def open_result(self):
        if self.require_result():
            self.open_path(self.run_path)

    def open_path(self, path):
        if os.name == 'nt':
            os.startfile(path.resolve())
        else:
            webbrowser.open(path.resolve().as_uri())

    def result_digest(self, run):
        if run == self.run_path:
            return self.run_summary['source_content_sha256']
        return json.loads((run / 'summary.json').read_text(encoding='utf-8'))['source_content_sha256']

    def archive_source(self):
        source = self.source_path
        result = self.full_result[1] if self.full_result else self.run_path
        if source is None or not source.is_file():
            selected = filedialog.askopenfilename(title='选择要原样保存的原始文件')
            if not selected:
                return
            source, result = Path(selected), None
        root = Path('runs/archives')
        self.task(
            '正在复制原件并核对 SHA-256…',
            lambda: archive_file(source, root, result),
            lambda entry: self.open_path(Path(entry['archive'])),
        )

    def show_archives(self):
        entries = archive_history(Path('runs/archives'))
        window = tk.Toplevel(self.root)
        window.title('原始备份归档')
        window.geometry('660x340')
        items = tk.Listbox(window)
        items.pack(fill='both', expand=True, padx=10, pady=10)
        for entry in entries:
            items.insert('end', f"{entry['created_utc']}   {entry['source_name']}   {entry['bytes']} 字节")

        def open_selected():
            selected = items.curselection()
            if selected:
                folder = Path(entries[selected[0]]['archive'])
                self.task(
                    '正在核对归档 SHA-256…',
                    lambda: verify_archive(folder),
                    lambda _: self.open_path(folder),
                )

        ttk.Button(window, text='校验并打开归档', command=open_selected).pack(
            anchor='e', padx=10, pady=(0, 10)
        )

    def push_json(self):
        if self.same_device() or not self.require_result():
            return
        serial, adb, run = self.device_ids['target'].get(), self.adb(), self.run_path
        if not self.run_summary.get('app_records', self.run_summary.get('app_format_candidates', 0)):
            raise MigrationError('本次没有可供手机 App 导入的记录。请检查认证方式或改用扫码。')
        if messagebox.askyesno(
            '复制明文备份',
            f'目标：{serial}。JSON 含密码，将复制到手机 Download 目录。继续？',
            parent=self.root,
        ):
            route = self.current_route()

            def done(remote):
                self.log_migration(
                    route, 'TRANSFERRED', 'adb_file_copy', count=self.run_summary.get('app_records')
                )
                self.status.set('已复制，等待手机端确认。请在手机导入工具中打开：' + remote)

            self.task(
                '正在复制导入 JSON…',
                lambda: adb.push_manager_json(serial, run / 'wifi-password-manager.json', new_run().name),
                done,
            )

    def pull_source(self):
        name = simpledialog.askstring(
            '取回导出文件', '输入旧机 Download 中的 JSON 或 GZip 文件名：', parent=self.root
        )
        if name:
            adb, serial, output = self.adb(), self.device_ids['source'].get(), new_run()
            self.task(
                '正在从旧机复制备份…',
                lambda: adb.pull_download(serial, name, output),
                lambda path: self.read(path, preview=True),
            )

    def install_helper(self):
        info = self.capabilities.get('target', {})
        sdk = str(info.get('sdk') or '')
        if sdk.isdecimal() and int(sdk) < 30:
            raise MigrationError('请先选择并检测 Android 11 或更新版本的新机。')
        project = PROJECT
        bundled = sorted(project.parent.glob('wifi-migrate-importer-v*-debug.apk'), reverse=True)
        apk = (
            str(bundled[0])
            if len(bundled) == 1
            else filedialog.askopenfilename(
                title='选择项目发布的 WiFi 导入助手 APK',
                initialdir=str(project.parent),
                initialfile=bundled[0].name if bundled else '',
                filetypes=[('Android APK', '*.apk')],
            )
        )
        serial = self.device_ids['target'].get()
        if apk and messagebox.askyesno(
            '安装或更新助手', f'目标手机：{serial}\nAPK：{Path(apk).name}\n继续安装？', parent=self.root
        ):
            adb = self.adb()
            self.task(
                '正在安装助手…',
                lambda: adb.install_helper(serial, apk),
                lambda _: self.status.set('已在新机核对助手安装。请复制 JSON 后打开助手。'),
            )

    def launch_helper(self):
        adb, serial = self.adb(), self.device_ids['target'].get()
        self.task(
            '正在打开手机助手…',
            lambda: adb.launch_helper(serial),
            lambda _: self.status.set('请在手机上选择 JSON 并按系统提示确认。'),
        )

    def read_helper_result(self):
        path = filedialog.askopenfilename(title='选择手机导入助手保存的结果 JSON')
        if not path:
            return
        payload = self.run_path / 'wifi-password-manager.json'

        def work():
            digest = file_digest(payload)
            source_count = len(json.loads(payload.read_text(encoding='utf-8')))
            return helper_results(path, digest, source_count)

        def done(details):
            legacy = details['report_version'] == 1
            if not legacy:
                details['counts'] = dict(Counter(row['state'] for row in details['rows']))
            else:
                for row in details['rows']:
                    row['reported_state'] = row.pop('state')
            evidence = 'legacy_helper_report_unverified' if legacy else 'imported_helper_report'
            self.log_migration('helper', 'UNKNOWN' if legacy else 'SUBMITTED', evidence, details=details)
            self.show_results()

        self.task('正在核对报告与导入文件…', work, done)

    def log_migration(self, route, state, evidence, **fields):
        if self.run_path is None:
            self.migration_events.append(
                dict(
                    time=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                    route=route,
                    state=state,
                    evidence=evidence,
                    target=self.device_ids['target'].get() or None,
                    **fields,
                )
            )
            return
        return record_event(
            self.run_path, route, self.device_ids['target'].get(), state, evidence=evidence, **fields
        )

    def confirm_result(self):
        self.scan.conceal()
        return results_ui.confirm_result(self)

    def show_results(self):
        self.scan.conceal()
        return results_ui.show_results(self)

    def open_review(self):
        if self.require_result():
            page = self.run_path / 'review.html'
            if not page.is_file():
                raise MigrationError('扫码清单已移动或丢失，请重新打开备份导出。')
            webbrowser.open(page.resolve().as_uri())

    def push(self):
        serial = self.device_ids['target'].get()
        if self.same_device() or not self.require_result():
            return
        if not self.run_summary.get('qr_written'):
            raise MigrationError('本次没有可复制的二维码。请查看扫码清单中的跳过原因。')
        if not messagebox.askyesno(
            '复制二维码到所选设备',
            f'目标设备：{serial}\n只复制二维码到 WiFiMigrate 图片目录。继续？',
            parent=self.root,
        ):
            return
        adb, serial, run = self.adb(), self.device_ids['target'].get(), self.run_path

        def done(result):
            self.log_migration('qr', 'TRANSFERRED', 'adb_file_copy', count=result['copied'])
            self.status.set(f"已复制 {result['copied']} 张二维码。请在手机扫码后核对。")

        self.task('正在复制二维码…', lambda: adb.push_qr(serial, run), done)

    def dry_run(self):
        self.reset_plan()
        self.import_job(False, None)

    def apply_import(self, limit):
        if (
            self.same_device()
            or not self.ready_to_save
            or not self.require_result()
            or (limit is None and not self.trial_visible)
        ):
            return
        serial = self.device_ids['target'].get()
        prompt = (
            '我已在目标手机的系统 WiFi 列表中核对试存条目。确认继续批量添加或更新网络？'
            if limit is None
            else '仅试存一条，可能更新同名配置。继续？'
        )
        if messagebox.askyesno('向所选新手机保存网络', f'目标设备：{serial}\n{prompt}', parent=self.root):
            if limit is None:
                self.log_migration('adb', 'SYSTEM_VISIBLE', 'user_confirmed_trial', count=1)
            else:
                self.trial_visible = False
            self.import_job(True, limit)

    def import_job(self, apply, limit):
        if not self.require_result():
            return
        adb, serial, records, run = self.adb(), self.device_ids['target'].get(), self.records, self.run_path
        confirmed = apply and limit is None and self.trial_visible
        report = import_report_path(run, serial)

        def trial_done(result):
            self.trial_visible = result['saved_list_visible'] == 1 and result['failed'] == 0
            self.log_migration(
                'adb',
                'SUBMITTED',
                'adb_trial_command',
                details={
                    'acknowledged': result['saved_list_visible'] + result['save_acknowledged_unverified']
                },
            )
            if self.trial_visible:
                self.log_migration('adb', 'SYSTEM_VISIBLE', 'adb_trial_list_readback', count=1)
            message = (
                '已在系统列表回读试存条目，请在手机核对后再批量保存。'
                if self.trial_visible
                else '试存未通过系统列表回读。请检查手机或改用其他方式，批量保存保持禁用。'
            )
            self.save_plan.set(message)
            self.status.set(message)
            self.update_controls()

        self.task(
            '正在检测和处理新手机；只有明确保存操作才会写入…',
            lambda: import_records(
                adb,
                serial,
                records,
                report,
                apply=apply,
                first_ready=limit == 1,
                resume=True,
                confirm_trial=confirmed,
                source_id=str(run.resolve()),
            ),
            trial_done if apply and limit == 1 else None,
        )


def launch():
    root = tk.Tk()
    Workbench(root)
    root.mainloop()
