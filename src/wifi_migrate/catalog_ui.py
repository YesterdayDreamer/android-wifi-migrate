"""An explicit selection never expands implicitly when a filter changes."""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import hashlib

from .catalog import CatalogIndex
from .core import qr_values
from .pdf import export_pdf
from .outputs import export_run
from .workflow import new_run
from .skin import style_workbench, icon, label, ScrollPage, BG, PAPER, LINE, MUTED, TEAL, WARN, MINT, face


def build_catalog(workbench, window):
    return Catalog(workbench, window)


class Catalog:
    def __init__(self, app, parent):
        self.app, self.parent = app, parent
        style_workbench(parent._root())
        self.records = app.records
        self.index = CatalogIndex(self.records)
        self.by_id = {r['id']: r for r in self.records}
        self.scannable = {r['id'] for r in self.records if qr_values(r)[0] is not None}
        self.problems = {
            k
            for k, (_, _, status) in self.index.values.items()
            if status not in ('可生成二维码', '扫码仅兼容 WPA2')
        }
        self.checked = set()
        self.current = None
        self.visible = self.index.matching()
        self.visible_set = set(self.visible)
        self.pending = None
        self.column, self.reverse = 0, False
        self.filter = 'all'
        self.query = tk.StringVar(parent)
        self.query_row()
        self.footer()
        self.table()
        self.new_details()
        self.feedback()
        self.trace = self.query.trace_add('write', self.schedule)
        self.tree.bind('<Destroy>', self.dispose)
        self.entry.bind('<Escape>', self.reset_filters)
        self.tree.bind('<Control-a>', self.select_all)
        self.tree.bind('<Escape>', self.clear_selection)
        self.tree.bind('<Button-1>', self.on_click)
        self.tree.bind('<space>', self.on_space)
        for key in ('Up', 'Down', 'Home', 'End'):
            self.tree.bind('<' + key + '>', self.on_arrow)

    def query_row(self):
        bar = ttk.Frame(self.parent, style='Page.TFrame')
        bar.pack(fill='x', pady=(0, 12))
        self.entry = ttk.Entry(bar, textvariable=self.query, width=10)
        self.entry.pack(side='left', fill='x', expand=True, padx=(0, 10))
        self.hint = label(
            self.entry,
            '  搜索网络或认证',
            color=MUTED,
            image=icon(bar, 'search', MUTED, 17),
            compound='left',
        )
        self.hint.bind('<Button-1>', lambda _: self.entry.focus_set())
        self.entry.bind('<FocusIn>', lambda _: self.hint.place_forget())
        self.entry.bind('<FocusOut>', lambda _: self.placeholder())
        self.placeholder()
        self.filters = {}
        for key, title, n in [
            ('all', '全部', len(self.records)),
            ('qr', '可扫码', len(self.scannable)),
            ('check', '需核对', len(self.problems)),
            ('same', '同名', len(self.index.same_names)),
        ]:
            b = ttk.Button(
                bar,
                text=f'{title} {n}',
                command=lambda key=key: self.set_filter(key),
                padding=(10, 8),
                cursor='hand2',
                style='Picked.TButton' if key == 'all' else 'TButton',
            )
            b.pack(side='left', padx=(5, 0))
            self.filters[key] = b
        self.reset = ttk.Button(
            bar, text='重置', command=self.reset_filters, style='Link.TButton', cursor='hand2'
        )
        self.reset.pack(side='left', padx=(4, 0))

    def placeholder(self):
        if self.query.get() or self.parent.focus_get() is self.entry:
            self.hint.place_forget()
        else:
            self.hint.place(x=9, rely=0.5, anchor='w')

    def footer(self):
        bar = ttk.Frame(self.parent, style='Page.TFrame')
        bar.pack(side='bottom', fill='x', pady=(14, 0))
        self.go = ttk.Button(bar, style='Primary.TButton', command=self.migrate, cursor='hand2')
        self.go.pack(side='right')
        self.export = ttk.Button(bar, text='导出与管理  ▾', command=self.export_options, cursor='hand2')
        self.export.pack(side='right', padx=9)
        self.summary = label(bar, bg=BG, bold=True)
        self.summary.pack(side='left')
        self.only = ttk.Button(
            bar, text='仅留可见', command=self.keep_visible, style='Link.TButton', cursor='hand2'
        )
        self.clear = ttk.Button(
            bar, text='清空勾选', command=self.clear_selection, style='Link.TButton', cursor='hand2'
        )
        self.clear.pack(side='left', padx=4)

    def table(self):
        body = tk.Frame(self.parent, bg=BG)
        body.pack(fill='both', expand=True)
        self.detail = tk.Frame(body, width=238, bg=PAPER, highlightthickness=1, highlightbackground=LINE)
        self.detail.pack_propagate(False)
        scroll = ScrollPage(self.detail, padding=12)
        scroll.pack(fill='both', expand=True)
        self.detail_body = scroll.body
        table = tk.Frame(body, bg=PAPER, highlightbackground=LINE, highlightthickness=1)
        table.pack(side='left', fill='both', expand=True)
        self.table_frame = table
        self.columns = [('ssid', '网络名称'), ('security', '认证方式'), ('status', '检查结果')]
        tree = self.tree = ttk.Treeview(
            table,
            columns=[k for k, _ in self.columns],
            height=5,
            show='tree headings',
            selectmode='none',
            takefocus=True,
        )
        scroll = ttk.Scrollbar(table, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        tree.pack(fill='both', expand=True)
        tree.column('#0', width=44, minwidth=40, stretch=False, anchor='center')
        tree.heading('#0', text='全选', command=self.toggle_all)
        for i, (key, title) in enumerate(self.columns):
            tree.heading(
                key, text=title + (' ↑' if i == 0 else ''), anchor='w', command=lambda i=i: self.sort(i)
            )
            tree.column(key, width=[150, 120, 144][i], minwidth=[80, 80, 105][i], stretch=True, anchor='w')
        tree.tag_configure('alternate', background='#F7FAFA')
        tree.tag_configure('issue', foreground=WARN)
        self.off = icon(tree, 'box', '#90A7AF', 20)
        self.on = icon(tree, 'checked', TEAL, 20)
        self.partial = icon(tree, 'partial', TEAL, 20)
        for i, key in enumerate(self.visible):
            name, security, status = self.index.values[key]
            tags = ['alternate'] if i % 2 else []
            if key in self.problems:
                tags.append('issue')
            compact = security.replace('-Personal', '').replace(', ', ' / ')
            tree.insert('', 'end', iid=key, image=self.off, values=(name, compact, status), tags=tags)
        self.empty = label(table, '没有匹配的网络\n请更换关键词或重置筛选', color=MUTED, justify='center')
        self.narrow = None

        def resize(event):
            narrow = event.width < 788 or event.height < 324
            if narrow != self.narrow:
                self.narrow = narrow
                self.position_details()

        body.bind('<Configure>', resize)

    def new_details(self):
        box = self.detail_body
        row = ttk.Frame(box)
        row.pack(fill='x')
        label(row, '网络详情', 11, True).pack(side='left')
        ttk.Button(row, text='关闭', command=self.dismiss, style='Quiet.TButton', padding=(6, 4)).pack(
            side='right'
        )
        self.name = label(box, size=12, bold=True, anchor='w', justify='left', wraplength=194)
        self.name.pack(fill='x', pady=(12, 6))
        self.security = label(box, size=9, color=MUTED, wraplength=194, justify='left')
        self.security.pack(anchor='w')
        self.passwd = ttk.Entry(box, font=('Consolas', 11), state='readonly', width=15)
        self.passwd.pack(fill='x', pady=(14, 4))
        act = ttk.Frame(box)
        act.pack(fill='x')
        self.reveal = ttk.Button(
            act, text='显示密码', style='Quiet.TButton', command=self.toggle_key, padding=(6, 6)
        )
        self.reveal.pack(side='left')
        self.copy = ttk.Button(act, text='复制', command=self.copy_key, padding=(9, 6))
        self.copy.pack(side='right')
        self.note = label(box, size=9, color=MUTED, wraplength=190, justify='left')
        self.note.pack(anchor='w', pady=(12, 0))
        self.revealed = False

    def position_details(self):
        if not self.current:
            return
        if self.narrow:
            self.detail.pack_forget()
            self.detail.place(relx=1, rely=0, anchor='ne', relheight=1, width=238)
            self.detail.lift()
        else:
            self.detail.place_forget()
            self.detail.pack(side='right', fill='y', padx=(12, 0), before=self.table_frame)

    def details(self, key):
        self.hide_password()
        self.current = key
        self.tree.selection_set(key)
        name, sec, status = self.index.values[key]
        row = self.by_id[key]
        self.name.configure(text=name if len(name) <= 34 else name[:33] + '…')
        self.security.configure(text=sec + ('  · 隐藏网络' if row['hidden'] else ''))
        has = bool(row['password'] and row['password'] != '*')
        self.set_key('••••••••' if has else '没有可用密码')
        for button in (self.reveal, self.copy):
            button.state(['!disabled' if has else 'disabled'])
        self.copy.configure(text='复制')
        self.note.configure(
            text={
                '需手动核对': '请在手机上检查认证类型和证书。',
                '密码冲突': '同一名称有不同密码，请核对后再勾选。',
                '扫码仅兼容 WPA2': '扫码将使用 WPA2 兼容配置。',
                '仅 App 候选': '仅可尝试 App 导入，请先核对手机兼容性。',
            }.get(status, status)
        )
        self.position_details()

    def dismiss(self):
        self.hide_password()
        self.detail.pack_forget()
        self.detail.place_forget()
        self.current = None
        self.tree.selection_set(())

    def set_key(self, text):
        self.passwd.configure(state='normal')
        self.passwd.delete(0, 'end')
        self.passwd.insert(0, text)
        self.passwd.configure(state='readonly')

    def hide_password(self):
        if self.revealed:
            self.revealed = False
            self.set_key('••••••••')
            self.reveal.configure(text='显示密码')

    def toggle_key(self):
        if self.revealed:
            self.hide_password()
        elif self.current:
            self.revealed = True
            self.set_key(self.by_id[self.current]['password'])
            self.reveal.configure(text='隐藏密码')

    def copy_key(self):
        if self.current:
            self.parent.clipboard_clear()
            self.parent.clipboard_append(self.by_id[self.current]['password'])
            self.copy.configure(text='已复制')
            self.app.status.set('已复制到系统剪贴板。请留意剪贴板历史记录和跨设备同步。')

    def on_click(self, event):
        key = self.tree.identify_row(event.y)
        if not key or self.tree.identify_region(event.x, event.y) not in ('cell', 'tree'):
            return
        self.tree.focus_set()
        self.tree.focus(key)
        if self.tree.identify_column(event.x) == '#0':
            self.toggle(key)
        else:
            self.details(key)
        return 'break'

    def on_space(self, _):
        if self.visible:
            self.toggle(self.tree.focus() or self.visible[0])
        return 'break'

    def on_arrow(self, event):
        if self.visible:
            focus = self.tree.focus()
            pos = self.visible.index(focus) if focus in self.visible_set else -1
            pos = {'Up': pos - 1, 'Down': pos + 1, 'Home': 0, 'End': len(self.visible) - 1}[event.keysym]
            key = self.visible[max(0, min(len(self.visible) - 1, pos))]
            self.tree.focus(key)
            self.tree.see(key)
            self.details(key)
        return 'break'

    def toggle(self, key):
        if self.app.busy or key not in self.visible_set:
            return
        self.tree.focus(key)
        self.checked.symmetric_difference_update((key,))
        self.tree.item(key, image=self.on if key in self.checked else self.off)

        self.feedback()

    def set_checked(self, keys):
        if self.app.busy:
            return
        for key in self.checked ^ keys:
            self.tree.item(key, image=self.on if key in keys else self.off)
        self.checked = keys

        self.feedback()

    def select_all(self, *_):
        self.flush()
        self.set_checked(self.checked | self.visible_set)
        return 'break'

    def toggle_all(self):
        self.flush()
        if self.visible_set <= self.checked:
            self.set_checked(self.checked - self.visible_set)
        else:
            self.select_all()

    def keep_visible(self):
        self.flush()
        self.set_checked(self.checked & self.visible_set)

    def clear_selection(self, *_):
        self.set_checked(set())
        return 'break'

    def schedule(self, *_):
        if self.pending is None:
            self.pending = self.tree.after_idle(self.refresh)

    def flush(self):
        if self.pending is not None:
            self.refresh()

    def set_filter(self, key):
        self.filter = key
        for k, b in self.filters.items():
            b.configure(style='Picked.TButton' if k == key else 'TButton')
        self.refresh()

    def reset_filters(self, *_):
        self.query.set('')
        self.set_filter('all')
        return 'break'

    def sort(self, i):
        self.reverse = not self.reverse if i == self.column else False
        self.column = i
        for j, (key, title) in enumerate(self.columns):
            suffix = (' ↓' if self.reverse else ' ↑') if i == j else ''
            self.tree.heading(key, text=title + suffix)
        self.refresh()

    def refresh(self):
        if self.pending is not None:
            self.tree.after_cancel(self.pending)
            self.pending = None
        self.placeholder()
        matches = self.index.matching(self.query.get(), self.filter == 'same', self.column, self.reverse)
        if self.filter in ('qr', 'check'):
            allowed = self.scannable if self.filter == 'qr' else self.problems
            matches = [k for k in matches if k in allowed]
        if matches != self.visible:
            self.visible = matches
            self.visible_set = set(matches)
            self.tree.set_children('', *matches)

            if self.current and self.current not in self.visible_set:
                self.dismiss()
            if self.tree.focus() not in self.visible_set:
                self.tree.focus('')
                self.tree.yview_moveto(0)
        self.feedback()

    def feedback(self):
        count = len(self.checked)
        hidden = len(self.checked - self.visible_set)
        text = f'已选 {count} / {len(self.records)}'
        if hidden:
            text += f'    含隐藏 {hidden} 条'
            self.only.pack(side='left')
        else:
            self.only.pack_forget()
            text += f'    匹配 {len(self.visible)} 条'
        self.summary.configure(text=text, fg=WARN if hidden else TEAL)
        self.tree.heading(
            '#0',
            text='',
            image=(
                self.on
                if self.visible and self.visible_set <= self.checked
                else self.partial if count > hidden else self.off
            ),
        )
        if self.visible:
            self.empty.place_forget()
        else:
            self.empty.place(relx=0.5, rely=0.5, anchor='center')
        self.go.configure(text=f'迁移所选  ({count})  →' if count else '请先勾选网络')
        self.enable_actions()
        self.app.selection_changed(count)

    def enable_actions(self):
        self.export.state(['disabled' if self.app.busy else '!disabled'])
        for b in (self.go, self.clear, self.only):
            b.state(['disabled' if self.app.busy or not self.checked else '!disabled'])

    def selected(self):
        self.flush()
        if self.app.busy or not self.checked:
            return []
        hidden = len(self.checked - self.visible_set)
        if hidden and not messagebox.askyesno(
            '确认选择范围',
            f'已勾选 {len(self.checked)} 条，其中 {hidden} 条不在当前筛选结果中。继续处理全部已选网络？',
            parent=self.app.root,
        ):
            return []
        return [r for r in self.records if r['id'] in self.checked]

    def migrate(self):
        rows = self.selected()
        if rows:
            self.app.transfer_rows(rows)

    def export_options(self):
        self.app.file_menu(self.export)

    def make_pdf(self):
        selected = {r['id'] for r in self.selected()}
        if not selected:
            return
        name = filedialog.asksaveasfilename(
            parent=self.app.root, defaultextension='.pdf', filetypes=[('PDF', '*.pdf')]
        )
        if name:

            def done(result):
                self.app.status.set(
                    f"已生成 {result['qr_count']} 张二维码，共 {result['pages']} 页。另有 {len(selected)-result['qr_count']} 条无法扫码。"
                )
                self.app.open_path(Path(name))

            run = self.app.run_path
            self.app.task(
                '正在排版 PDF…',
                lambda: export_pdf(run, name, selected, preview=self.records if run is None else None),
                done,
            )

    def export_selected(self):
        rows = self.selected()
        if not rows or not messagebox.askyesno(
            '导出所选网络',
            f'将为 {len(rows)} 条网络生成含密码的 JSON、CSV、二维码和离线清单，保存在本机 runs 文件夹。继续？',
            parent=self.app.root,
        ):
            return
        output = new_run()
        source = self.app.run_summary['source_content_sha256']
        digest = hashlib.sha256(
            (source + ':' + ','.join(sorted(r['id'] for r in rows))).encode()
        ).hexdigest()

        def done(summary):
            self.app.cached_selection = tuple(r['id'] for r in rows), output, summary
            self.app.status.set('已导出所选网络。' + str(output.resolve()))
            self.app.open_path(output)

        self.app.task('正在导出所选网络…', lambda: export_run(rows, output, digest, 'selected'), done)

    def dispose(self, _):
        if self.pending is not None:
            self.tree.after_cancel(self.pending)
        self.query.trace_remove('write', self.trace)
