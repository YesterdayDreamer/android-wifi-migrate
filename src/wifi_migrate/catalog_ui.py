"""Local network browser and selection for derived exports."""
from pathlib import Path
import hashlib
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .catalog import CatalogIndex
from .pdf import export_pdf
from .outputs import export_run
from .workflow import new_run


def build_catalog(workbench, window):
    records, run = workbench.records, workbench.run_path
    index = CatalogIndex(records)
    by_id = {row['id']: row for row in records}
    controls = ttk.Frame(window, padding=(0, 4))
    controls.pack(fill='x')
    query = tk.StringVar(window)
    ttk.Label(controls, text='名称 / 认证 / 检查结果').pack(side='left')
    entry = ttk.Entry(controls, textvariable=query, width=12)
    entry.pack(side='left', padx=8, fill='x', expand=True)
    same_name = tk.BooleanVar(window)
    ttk.Checkbutton(controls, text='只看同名', variable=same_name).pack(side='left')
    actions = ttk.Frame(window, padding=(0, 6))
    actions.pack(side='bottom', fill='x')
    table = ttk.Frame(window)
    table.pack(fill='both', expand=True)
    columns = [('ssid', '名称', 290), ('security', '认证', 210), ('status', '检查结果', 140)]
    tree = ttk.Treeview(table, columns=[key for key, _, _ in columns], height=7,
                        show='headings', selectmode='extended')
    scroll = ttk.Scrollbar(table, orient='vertical', command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right', fill='y')
    tree.pack(fill='both', expand=True)
    sort_column, reverse = 0, False
    visible = index.matching()
    hidden_selection = set()
    pending = None

    def feedback(*_):
        picked = tree.selection()
        count = len(picked) + len(hidden_selection)
        text = f'匹配 {len(visible)} / {len(records)}'
        if count:
            text += f' · 已选 {count}'
            if hidden_selection:
                text += f'（隐藏 {len(hidden_selection)}）'
        elif visible:
            text += ' · 未选时使用匹配项'
        else:
            text += ' · 请调整筛选'
        summary.configure(text=text)
        clear_button.state(['!disabled' if count else 'disabled'])
        all_button.state(['!disabled' if visible else 'disabled'])
        password_button.state(['!disabled' if len(picked) == count == 1 else 'disabled'])
        for button in batch_buttons:
            button.state(['!disabled' if count or visible else 'disabled'])

    def refresh():
        nonlocal visible, hidden_selection, pending
        if pending is not None:
            tree.after_cancel(pending)
            pending = None
        matches = index.matching(query.get(), same_name.get(), sort_column, reverse)
        if matches != visible:
            # Detached Tk items may retain stale selection bits. Reapply only
            # the IDs that still belong to the explicit cross-filter selection.
            selected = hidden_selection.union(tree.selection())
            focus = tree.focus()
            tree.set_children('', *matches)
            visible = matches
            hidden_selection = selected.difference(matches)
            tree.selection_set(tuple(selected - hidden_selection))
            if focus and focus in matches:
                tree.see(focus)
            else:
                tree.focus('')
                tree.yview_moveto(0)
        feedback()

    def schedule(*_):
        nonlocal pending
        if pending is None:
            pending = tree.after_idle(refresh)

    def sort(column):
        nonlocal sort_column, reverse
        reverse = not reverse if column == sort_column else False
        sort_column = column
        for i, (key, title, _) in enumerate(columns):
            arrow = (' ▼' if reverse else ' ▲') if i == column else ''
            tree.heading(key, text=title + arrow)
        refresh()

    def reset_filters(*_):
        query.set('')
        same_name.set(False)
        refresh()
        return 'break'

    def select_all(*_):
        if pending is not None:
            refresh()
        tree.selection_set(visible)
        feedback()
        return 'break'

    def clear_selection(*_):
        hidden_selection.clear()
        tree.selection_set(())
        feedback()
        return 'break'

    def show_key():
        if workbench.busy:
            return
        if pending is not None:
            refresh()
        selected = tree.selection()
        if len(selected) == 1 and not hidden_selection:
            messagebox.showinfo('所选网络的密钥', by_id[selected[0]]['password'] or '此条没有密钥。',
                                parent=workbench.root)

    def selection():
        if workbench.busy:
            return set()
        if pending is not None:
            refresh()
        selected = hidden_selection.union(tree.selection())
        if hidden_selection and not messagebox.askyesno(
                '确认选择范围',
                f'已选 {len(selected)} 条，其中 {len(hidden_selection)} 条被当前筛选隐藏。'
                '继续处理全部已选网络？\n只处理当前匹配项时，请先清空选择。',
                parent=workbench.root):
            return set()
        return selected or set(visible)

    def make_pdf():
        selected = selection()
        if not selected:
            return
        target = filedialog.asksaveasfilename(parent=workbench.root, defaultextension='.pdf', filetypes=[('PDF', '*.pdf')])
        if target:
            def done(result):
                workbench.status.set(f"PDF 已生成 {result['qr_count']} 张二维码，共 {result['pages']} 页。"
                                     f"所选中另有 {len(selected) - result['qr_count']} 条无法生成二维码。")
                workbench.open_path(Path(target))

            workbench.task(f'正在排版 PDF（{len(selected)} 条）…',
                           lambda: export_pdf(run, target, selected, preview=records if run is None else None),
                           done)

    def export_selected(migrate=False):
        selected = selection()
        if not selected:
            return
        output = new_run()

        def work():
            rows = [row for row in records if row['id'] in selected]
            source = workbench.result_digest(run)
            digest = hashlib.sha256((source + ':' + ','.join(sorted(selected))).encode()).hexdigest()
            return rows, export_run(rows, output, digest, 'selected')

        def done(result):
            rows, summary = result
            if migrate:
                workbench.use_subset(rows, output, summary)
            else:
                workbench.open_path(output)

        workbench.task(f'正在导出 {len(selected)} 条网络…', work, done)

    def button(parent, label, command):
        widget = ttk.Button(parent, text=label, command=command)
        widget.pack(side='left', padx=(0, 5))
        return widget

    button(controls, '重置筛选', reset_filters)
    all_button = button(controls, '全选匹配', select_all)
    clear_button = button(controls, '清空选择', clear_selection)
    password_button = button(actions, '查看密码', show_key)
    batch_buttons = [button(actions, '导出所选', export_selected), button(actions, '生成 PDF', make_pdf),
                     button(actions, '迁移所选 →', lambda: export_selected(True))]
    summary = ttk.Label(actions)
    summary.pack(side='right')
    for i, (key, title, width) in enumerate(columns):
        tree.heading(key, text=title + (' ▲' if i == 0 else ''), anchor='w', command=lambda column=i: sort(column))
        tree.column(key, width=width)
    tree.tag_configure('alternate', background='#f1f6fa')
    tree.tag_configure('conflict', foreground='#914609')
    for i, key in enumerate(visible):
        tags = ['alternate'] if i % 2 else []
        if index.values[key][2] in ('密码冲突', '同名不同配置', '同名不同认证', '需补全密钥', '需手动核对'):
            tags.append('conflict')
        tree.insert('', 'end', iid=key, values=index.values[key], tags=tags)
    feedback()
    query_trace = query.trace_add('write', schedule)
    same_name_trace = same_name.trace_add('write', schedule)

    def dispose(_event):
        # Replacing a backup destroys these widgets. Release the callbacks
        # that would otherwise retain the old records in the Tcl interpreter.
        if pending is not None:
            tree.after_cancel(pending)
        query.trace_remove('write', query_trace)
        same_name.trace_remove('write', same_name_trace)

    entry.bind('<Escape>', reset_filters)
    tree.bind('<Control-a>', select_all)
    tree.bind('<Escape>', clear_selection)
    tree.bind('<<TreeviewSelect>>', feedback)
    tree.bind('<Destroy>', dispose)
