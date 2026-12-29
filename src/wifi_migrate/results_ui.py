"""Dialogs for recording manual phone verification and inspecting migration evidence."""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from .migration import ROUTE_LABELS

BG = '#F4F7F8'
CARD_BG = '#FFFFFF'
PRIMARY = '#087F73'
PRIMARY_HOVER = '#0A9184'
PRIMARY_SOFT = '#E7F4F2'
TEXT_PRIMARY = '#142E36'
TEXT_SECONDARY = '#556D76'
BORDER = '#D6E1E4'
SUBTLE_BG = '#F8FAFB'

WARN_FG = '#9A4A0A'
WARN_BG = '#FEF4E8'
WARN_BORDER = '#E8C59B'
INFO_FG = '#185A72'
INFO_BG = '#EAF3F7'
ERR_FG = '#B42318'
ERR_BG = '#FEECEB'
MUTED_BG = '#EEF3F4'

FONT_FAMILY = 'Microsoft YaHei UI' if os.name == 'nt' else 'TkDefaultFont'
MONO_FAMILY = 'Consolas' if os.name == 'nt' else 'TkFixedFont'

STAGE_SPECS = (
    ('passive', '1 文件传输', '复制到手机'),
    ('submitted', '2 提交记录', '提交导入请求'),
    ('visible', '3 系统列表可见', '已保存列表核对'),
    ('reconnected', '4 重连已验证', '开关 Wi-Fi 实测'),
)

STATE_META = {
    'TRANSFERRED': {
        'stage': 1,
        'label': '文件已复制 · 待手机操作',
        'short': '已复制文件，等待手机操作',
        'accent': WARN_FG,
        'badge_bg': WARN_BG,
        'badge_fg': WARN_FG,
    },
    'SUBMITTED': {
        'stage': 2,
        'label': '已提交 · 待核对列表',
        'short': '已收到提交回报，尚未核对系统列表',
        'accent': INFO_FG,
        'badge_bg': INFO_BG,
        'badge_fg': INFO_FG,
    },
    'SYSTEM_VISIBLE': {
        'stage': 3,
        'label': '系统列表可见',
        'short': '已在系统已保存网络列表中确认可见',
        'accent': '#0B6E7A',
        'badge_bg': '#E6F4F6',
        'badge_fg': '#0B6E7A',
    },
    'AUTO_RECONNECT_VERIFIED': {
        'stage': 4,
        'label': '已验证自动重连',
        'short': '已确认关开 Wi-Fi 后可自动重连',
        'accent': PRIMARY,
        'badge_bg': PRIMARY_SOFT,
        'badge_fg': PRIMARY,
    },
    'UNKNOWN': {
        'stage': 0,
        'label': '未验证（旧版报告）',
        'short': '缺少逐条 ID 或批次证据，未计入已验证进度',
        'accent': ERR_FG,
        'badge_bg': ERR_BG,
        'badge_fg': ERR_FG,
    },
}

EVIDENCE_LABELS = {
    'adb_file_copy': 'ADB 文件复制（未触发保存）',
    'adb_command_and_list_check': 'ADB 写入命令与系统列表回读',
    'adb_trial_command': 'ADB 单条试存命令',
    'adb_trial_list_readback': 'ADB 试存条目系统列表回读',
    'imported_helper_report': '导入助手 v2 批次核对报告',
    'legacy_helper_report_unverified': '旧版导入助手自报结果（未验证）',
    'user_confirmed': '用户手机端人工核对',
    'user_confirmed_trial': '用户确认试存条目可见',
}

COUNT_LABELS = {
    'processed': '已处理',
    'saved_list_visible': '列表可见',
    'save_acknowledged_unverified': '回报未验证',
    'failed': '失败',
    'skipped': '跳过',
    'SYSTEM_CONFIRMED': '系统确认',
    'ALREADY_EXISTS': '已存在',
    'FAILED': '失败',
    'SKIPPED': '跳过',
    'UNKNOWN': '未知',
    'NOT_STARTED': '未开始',
}

ROW_STATE_LABELS = {
    'saved_list_visible': '列表可见',
    'save_acknowledged_unverified': '已回报未验证',
    'failed': '失败',
    'skipped': '跳过',
    'SYSTEM_CONFIRMED': '系统确认',
    'ALREADY_EXISTS': '已存在',
    'FAILED': '失败',
    'SKIPPED': '跳过',
    'UNKNOWN': '未知',
    'NOT_STARTED': '未开始',
}

SENSITIVE_KEYS = frozenset(
    {
        'password',
        'passphrase',
        'psk',
        'presharedkey',
        'pre_shared_key',
        'secret',
        'key',
        'keymaterial',
        'key_material',
        'raw_key',
        'wifi_key',
        'credential',
        'credentials',
        'token',
        'qr_payload',
        'wifi_qr',
    }
)


def _font(size=10, weight='normal', *, mono=False):
    family = MONO_FAMILY if mono else FONT_FAMILY
    return (family, size, weight) if weight != 'normal' else (family, size)


def _ensure_button_styles(root):
    """Apply fallback ttk button styles only if the host Workbench did not define them."""
    style = ttk.Style(root)
    if not style.configure('Primary.TButton', 'background'):
        if 'clam' in style.theme_names() and style.theme_use() in (
            'vista',
            'xpnative',
            'winnative',
            'default',
        ):
            style.theme_use('clam')
        style.configure(
            'TButton', font=_font(10), padding=(10, 5), background=CARD_BG, foreground=TEXT_PRIMARY
        )
        style.configure(
            'Primary.TButton',
            font=_font(10),
            padding=(12, 5),
            background=PRIMARY,
            foreground=CARD_BG,
            bordercolor=PRIMARY,
        )
        style.map(
            'Primary.TButton',
            background=[('disabled', '#DCE5E8'), ('active', PRIMARY_HOVER), ('pressed', '#06665C')],
            foreground=[('disabled', '#8598A0')],
        )


def _bind_subtree(widget, sequence, callback):
    widget.bind(sequence, callback)
    for child in widget.winfo_children():
        _bind_subtree(child, sequence, callback)


def _place_dialog(dialog, parent, width, height):
    dialog.update_idletasks()
    parent.update_idletasks()
    screen_w = max(dialog.winfo_screenwidth(), 800)
    screen_h = max(dialog.winfo_screenheight(), 600)
    max_w = max(440, min(780, screen_w - 32))
    max_h = max(400, min(576, screen_h - 48))
    fit_w = min(max(width, dialog.winfo_reqwidth() + 8), max_w)
    fit_h = min(max(height, dialog.winfo_reqheight() + 8), max_h)
    if parent.winfo_viewable():
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        x = max(12, min(px + (pw - fit_w) // 2, screen_w - fit_w - 12))
        y = max(12, min(py + (ph - fit_h) // 2, screen_h - fit_h - 24))
        dialog.geometry(f'{fit_w}x{fit_h}+{x}+{y}')
    else:
        dialog.geometry(f'{fit_w}x{fit_h}')
    dialog.placed_size = (fit_w, fit_h)


def _make_card(parent, *, bg=CARD_BG, border=BORDER, padx=14, pady=12):
    frame = tk.Frame(
        parent, bg=bg, highlightthickness=1, highlightbackground=border, highlightcolor=border, bd=0
    )
    inner = tk.Frame(frame, bg=bg)
    inner.pack(fill='both', expand=True, padx=padx, pady=pady)
    return frame, inner


def sanitize_details(value):
    """Recursively redact any credential-like key or Wi-Fi QR payload before display."""
    if isinstance(value, dict):
        cleaned = {}
        for raw_key, item in value.items():
            key_text = str(raw_key)
            normalized = key_text.strip().lower().replace('-', '_')
            if (
                normalized in SENSITIVE_KEYS
                or 'password' in normalized
                or 'passphrase' in normalized
                or 'secret' in normalized
                or 'psk' in normalized
            ):
                cleaned[key_text] = '[已隐藏]'
            else:
                cleaned[key_text] = sanitize_details(item)
        return cleaned
    if isinstance(value, list):
        return [sanitize_details(item) for item in value]
    if isinstance(value, str) and value.upper().startswith('WIFI:') and ';P:' in value.upper():
        return '[已隐藏]'
    return value


def _format_timestamp(raw):
    if not raw or not isinstance(raw, str):
        return '时间未知'
    try:
        parsed = datetime.fromisoformat(raw.replace('Z', '+00:00'))
        return parsed.strftime('%Y-%m-%d %H:%M:%S UTC')
    except ValueError:
        return raw


def _event_stage(event):
    state = event.get('state', '')
    evidence = event.get('evidence', '')
    if evidence == 'legacy_helper_report_unverified':
        return 0
    return STATE_META.get(state, {}).get('stage', 0)


def _highest_stage(events):
    highest = 0
    has_unverified_legacy = False
    for event in events:
        stage = _event_stage(event)
        if stage > highest:
            highest = stage
        if event.get('evidence') == 'legacy_helper_report_unverified':
            has_unverified_legacy = True
    return highest, has_unverified_legacy


def _stage_summary_copy(events, highest, has_legacy, has_run_path):
    if not events:
        if has_run_path:
            return (
                '当前仅完成本地导出，尚无手机迁移记录。导出文件本身不代表手机已保存，完成手机端操作后请记录核对结果。',
                WARN_BG,
                WARN_FG,
                WARN_BORDER,
            )
        return (
            '当前仅在内存中预览。可点击「记录核对结果」补充手机上的实际验证情况。',
            SUBTLE_BG,
            TEXT_SECONDARY,
            BORDER,
        )
    if highest == 0 and has_legacy:
        return (
            '目前仅有旧版助手自报结果，缺少逐条 ID 与批次证据，不能视作已保存；请在手机系统列表核对后补充记录。',
            ERR_BG,
            ERR_FG,
            '#F0C4C1',
        )
    if highest == 1:
        return (
            '目前仅记录了被动文件传输（复制文件到手机），尚未触发或确认手机系统保存。',
            WARN_BG,
            WARN_FG,
            WARN_BORDER,
        )
    if highest == 2:
        return (
            '已收到提交回报，但提交记录不等于手机已保存或可正常联网；请在手机「已保存网络」列表核对后补充记录。',
            INFO_BG,
            INFO_FG,
            '#C5DCE6',
        )
    if highest == 3:
        return (
            '部分或全部网络已在系统列表中核对，具体条数见下方记录。可开关 Wi-Fi 验证自动重连。',
            '#E6F4F6',
            '#0B6E7A',
            '#B9DCE2',
        )
    if highest == 0:
        return ('记录未通过核对，请先在手机上检查。', WARN_BG, WARN_FG, WARN_BORDER)
    return (
        '已记录自动重连验证证据。若本地目录仍留有含密码的导出文件，迁移完成后请及时妥善保管或清理。',
        PRIMARY_SOFT,
        PRIMARY,
        '#A9D6D0',
    )


def _summarize_details(details):
    if not isinstance(details, dict) or not details:
        return ''
    parts = []
    counts = details.get('counts')
    if isinstance(counts, dict):
        for key, value in counts.items():
            if isinstance(value, int):
                parts.append(f'{COUNT_LABELS.get(key, key)} {value}')
    for key, label in (
        ('processed_count', '已处理'),
        ('unprocessed_count', '未开始'),
        ('cancelled_batches', '取消批次'),
        ('acknowledged', '已回报'),
    ):
        value = details.get(key)
        if isinstance(value, int):
            parts.append(f'{label} {value}')
    if details.get('partial'):
        parts.append('部分完成')
    return ' · '.join(parts)


def _format_detail_text(details):
    clean = sanitize_details(details)
    lines = []
    summary_line = _summarize_details(clean)
    if summary_line:
        lines.append('统计摘要：' + summary_line)
    rows = clean.get('rows') if isinstance(clean, dict) else None
    if isinstance(rows, list) and rows:
        lines.append(f'逐条记录（共 {len(rows)} 条，不含密码）：')
        for index, row in enumerate(rows[:30], 1):
            if isinstance(row, dict):
                item_id = row.get('id') or row.get('index') or index
                state_key = row.get('state') or row.get('reported_state') or 'UNKNOWN'
                state_text = ROW_STATE_LABELS.get(state_key, str(state_key))
                extras = []
                if 'batch' in row:
                    extras.append(f"批次 {row['batch']}")
                if row.get('reason'):
                    extras.append(str(row['reason']))
                suffix = f"（{'，'.join(extras)}）" if extras else ''
                lines.append(f'  {index:>2}. [{state_text}] {item_id}{suffix}')
            else:
                lines.append(f'  {index:>2}. {row}')
        if len(rows) > 30:
            lines.append(f'  … 其余 {len(rows) - 30} 条已折叠在下方完整 JSON 中')
    if lines:
        lines.append('')
        lines.append('原始结构化证据（已脱敏）：')
    lines.append(json.dumps(clean, ensure_ascii=False, indent=2))
    return '\n'.join(lines)


def _load_events(app):
    run_path = getattr(app, 'run_path', None)
    if run_path is not None:
        report_path = Path(run_path) / 'migration-results.json'
        if report_path.is_file():
            try:
                document = json.loads(report_path.read_text(encoding='utf-8'))
                events = document.get('events', []) if isinstance(document, dict) else None
                if not isinstance(events, list) or any(
                    not isinstance(e, dict)
                    or any(not isinstance(e.get(k, ''), str) for k in ('route', 'state', 'evidence'))
                    for e in events
                ):
                    return [], report_path, '迁移报告格式异常（events 字段不是列表）。'
                return list(getattr(app, 'migration_events', [])) + events, report_path, None
            except (OSError, ValueError):
                return [], report_path, '无法读取迁移报告文件，请检查文件是否被占用或损坏。'
        return list(getattr(app, 'migration_events', [])), report_path, None
    in_memory = getattr(app, 'migration_events', None)
    if isinstance(in_memory, list):
        return list(in_memory), None, None
    return [], None, None


def _target_label(app):
    device_ids = getattr(app, 'device_ids', None)
    if isinstance(device_ids, dict) and 'target' in device_ids:
        target_var = device_ids['target']
        serial = target_var.get() if hasattr(target_var, 'get') else str(target_var or '')
        if serial:
            return serial
    return '未连接设备（如系统扫码）'


def confirm_result(app):
    """Open a structured modal dialog for recording manual verification on the target phone."""
    if getattr(app, 'busy', False):
        return None
    records = getattr(app, 'records', None) or []
    max_count = len(records) or int((getattr(app, 'run_summary', None) or {}).get('records') or 0)
    if max_count <= 0:
        messagebox.showinfo('先读取资料', '请先导入备份或选择网络，再记录手机核对结果。', parent=app.root)
        return None

    existing = getattr(app, '_confirm_dialog', None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        existing.focus_force()
        return existing

    _ensure_button_styles(app.root)
    dialog = tk.Toplevel(app.root)
    app._confirm_dialog = dialog
    dialog.title('记录手机核对结果')
    dialog.configure(bg=BG)
    dialog.minsize(460, 440)
    dialog.transient(app.root)

    current_route = 'qr'
    if callable(getattr(app, 'current_route', None)):
        try:
            current_route = app.current_route()
        except Exception:
            current_route = 'qr'
    if current_route not in ROUTE_LABELS:
        current_route = 'qr'

    route_keys = list(ROUTE_LABELS.keys())
    route_names = [ROUTE_LABELS[key] for key in route_keys]
    route_var = tk.StringVar(dialog, value=ROUTE_LABELS[current_route])
    state_var = tk.StringVar(dialog, value='SYSTEM_VISIBLE')
    count_var = tk.StringVar(dialog, value='1')
    error_var = tk.StringVar(dialog, value='')

    # Footer reserved first so buttons stay visible on 800x600 screens.
    footer_sep = tk.Frame(dialog, bg=BORDER, height=1)
    footer_sep.pack(side='bottom', fill='x')
    footer = tk.Frame(dialog, bg=CARD_BG, padx=16, pady=10)
    footer.pack(side='bottom', fill='x')

    body = tk.Frame(dialog, bg=BG, padx=16, pady=10)
    body.pack(fill='both', expand=True)

    # Header
    tk.Label(
        body, text='记录手机核对结果', font=_font(13, 'bold'), bg=BG, fg=TEXT_PRIMARY, anchor='w'
    ).pack(fill='x')
    tk.Label(
        body,
        text='仅记录迁移方式、核对级别与条数，绝不保存任何 Wi-Fi 密码。',
        font=_font(9),
        bg=BG,
        fg=TEXT_SECONDARY,
        anchor='w',
    ).pack(fill='x', pady=(2, 8))

    # Context card: route & target device
    ctx_card, ctx_inner = _make_card(body, padx=12, pady=8)
    ctx_card.pack(fill='x', pady=(0, 8))
    ctx_inner.columnconfigure(1, weight=1)
    tk.Label(ctx_inner, text='迁移方式', font=_font(9, 'bold'), bg=CARD_BG, fg=TEXT_SECONDARY).grid(
        row=0, column=0, sticky='w', padx=(0, 10)
    )
    route_box = ttk.Combobox(
        ctx_inner, textvariable=route_var, values=route_names, state='readonly', width=22
    )
    route_box.grid(row=0, column=1, sticky='ew')
    tk.Label(ctx_inner, text='目标设备', font=_font(9, 'bold'), bg=CARD_BG, fg=TEXT_SECONDARY).grid(
        row=1, column=0, sticky='w', padx=(0, 10), pady=(6, 0)
    )
    tk.Label(
        ctx_inner,
        text=_target_label(app),
        font=_font(9, mono=True),
        bg=CARD_BG,
        fg=TEXT_PRIMARY,
        anchor='w',
    ).grid(row=1, column=1, sticky='w', pady=(6, 0))

    # Verification level cards
    tk.Label(
        body,
        text='1. 选择你在手机上实际核对到的程度',
        font=_font(10, 'bold'),
        bg=BG,
        fg=TEXT_PRIMARY,
        anchor='w',
    ).pack(fill='x', pady=(0, 6))

    option_widgets = {}
    options = (
        (
            'SYSTEM_VISIBLE',
            '仅核对「系统已保存网络」列表',
            '已在新手机系统设置中看到对应网络名称，尚未实测开关 Wi-Fi 自动重连。',
            '阶段 3 · 系统可见',
        ),
        (
            'AUTO_RECONNECT_VERIFIED',
            '已验证关开 Wi-Fi 后自动重连',
            '已在新手机关闭并重新开启 Wi-Fi，确认目标网络能够自动连接且认证正常。',
            '阶段 4 · 重连验证',
        ),
    )

    def select_state(value):
        state_var.set(value)
        error_var.set('')
        for key, parts in option_widgets.items():
            active = key == value
            bg = PRIMARY_SOFT if active else CARD_BG
            border = PRIMARY if active else BORDER
            badge_bg = PRIMARY if active else MUTED_BG
            badge_fg = CARD_BG if active else TEXT_SECONDARY
            parts['card'].configure(bg=bg, highlightbackground=border, highlightcolor=border)
            for widget in parts['surface']:
                widget.configure(bg=bg)
            parts['dot'].configure(
                text='●' if active else '○', fg=PRIMARY if active else TEXT_SECONDARY, bg=bg
            )
            parts['badge'].configure(bg=badge_bg, fg=badge_fg)

    for value, title, desc, badge in options:
        card = tk.Frame(
            body,
            bg=CARD_BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=BORDER,
            bd=0,
            cursor='hand2',
        )
        card.pack(fill='x', pady=(0, 6))
        inner = tk.Frame(card, bg=CARD_BG)
        inner.pack(fill='x', padx=12, pady=7)
        top = tk.Frame(inner, bg=CARD_BG)
        top.pack(fill='x')
        dot = tk.Label(top, text='○', font=_font(11, 'bold'), bg=CARD_BG, fg=TEXT_SECONDARY)
        dot.pack(side='left', padx=(0, 6))
        title_lbl = tk.Label(top, text=title, font=_font(10, 'bold'), bg=CARD_BG, fg=TEXT_PRIMARY)
        title_lbl.pack(side='left')
        badge_lbl = tk.Label(
            top, text=badge, font=_font(8, 'bold'), bg=MUTED_BG, fg=TEXT_SECONDARY, padx=6, pady=2
        )
        badge_lbl.pack(side='right')
        desc_lbl = tk.Label(
            inner,
            text=desc,
            font=_font(9),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
            justify='left',
            wraplength=460,
            anchor='w',
        )
        desc_lbl.pack(fill='x', padx=(18, 0), pady=(2, 0))
        option_widgets[value] = {
            'card': card,
            'surface': (inner, top, title_lbl, desc_lbl),
            'dot': dot,
            'badge': badge_lbl,
        }
        _bind_subtree(card, '<Button-1>', lambda _e, val=value: select_state(val))

    select_state('SYSTEM_VISIBLE')

    # Verified count card
    tk.Label(
        body, text='2. 填写本次实际核对的条数', font=_font(10, 'bold'), bg=BG, fg=TEXT_PRIMARY, anchor='w'
    ).pack(fill='x', pady=(2, 5))
    count_card, count_inner = _make_card(body, padx=12, pady=8)
    count_card.pack(fill='x')
    row = tk.Frame(count_inner, bg=CARD_BG)
    row.pack(fill='x')

    def set_count(num):
        clamped = max(1, min(max_count, num))
        count_var.set(str(clamped))
        error_var.set('')

    def step_count(delta):
        try:
            current = int(count_var.get().strip())
        except ValueError:
            current = 1
        set_count(current + delta)

    ttk.Button(row, text='−', width=3, command=lambda: step_count(-1)).pack(side='left')
    spin = ttk.Spinbox(row, from_=1, to=max_count, textvariable=count_var, width=5, justify='center')
    spin.pack(side='left', padx=5)
    ttk.Button(row, text='+', width=3, command=lambda: step_count(1)).pack(side='left')
    tk.Label(row, text=f'条（1–{max_count}）', font=_font(9), bg=CARD_BG, fg=TEXT_SECONDARY).pack(
        side='left', padx=(6, 0)
    )
    if max_count > 1:
        ttk.Button(row, text=f'全部 {max_count}', command=lambda: set_count(max_count)).pack(side='right')
        ttk.Button(row, text='1 条', command=lambda: set_count(1)).pack(side='right', padx=(0, 5))

    error_label = tk.Label(
        count_inner, textvariable=error_var, font=_font(9), bg=CARD_BG, fg=ERR_FG, anchor='w'
    )
    error_label.pack(fill='x', pady=(3, 0))

    def close_dialog(_event=None):
        if getattr(app, '_confirm_dialog', None) is dialog:
            app._confirm_dialog = None
        if dialog.winfo_exists():
            dialog.destroy()
        report = getattr(app, '_results_dialog', None)
        if report and report.winfo_exists():
            report.grab_set()

    def submit(_event=None):
        raw = count_var.get().strip()
        try:
            count = int(raw)
        except ValueError:
            error_var.set(f'请输入 1 到 {max_count} 之间的整数。')
            return
        if not (1 <= count <= max_count):
            error_var.set(f'条数超出范围，请输入 1 到 {max_count}。')
            return
        selected_label = route_var.get()
        route = next((key for key, label in ROUTE_LABELS.items() if label == selected_label), current_route)
        state = state_var.get()
        try:
            app.log_migration(route, state, 'user_confirmed', count=count)
        except TypeError:
            error_var.set('当前尚未生成本地运行目录，请先导出或迁移后再记录核对结果。')
            return
        except Exception as exc:
            error_var.set(str(exc) or '保存核对记录失败，请检查当前结果目录。')
            return
        close_dialog()
        if callable(getattr(app, 'show_results', None)):
            app.show_results()
        else:
            show_results(app)

    tk.Label(
        footer,
        text='保存后将刷新迁移报告' if app.run_path else '核对记录仅在本轮保留',
        font=_font(9),
        bg=CARD_BG,
        fg=TEXT_SECONDARY,
    ).pack(side='left')
    save_btn = ttk.Button(footer, text='保存核对记录', style='Primary.TButton', command=submit)
    save_btn.pack(side='right')
    cancel_btn = ttk.Button(footer, text='取消', command=close_dialog)
    cancel_btn.pack(side='right', padx=(0, 8))

    # Expose lightweight handles for callers/tests without polluting business logic.
    dialog.state_var = state_var
    dialog.route_var = route_var
    dialog.count_var = count_var
    dialog.error_var = error_var
    dialog.save_button = save_btn
    dialog.cancel_button = cancel_btn
    dialog.select_state = select_state
    dialog.submit = submit

    _place_dialog(dialog, app.root, 550, 500)
    dialog.bind('<Escape>', close_dialog)
    dialog.bind('<Return>', submit)
    dialog.protocol('WM_DELETE_WINDOW', close_dialog)
    try:
        dialog.grab_set()
    except tk.TclError:
        pass
    dialog.focus_set()
    return dialog


def show_results(app):
    """Open the migration evidence report dialog with stage ladder and expandable details."""
    existing = getattr(app, '_results_dialog', None)
    if existing is not None and existing.winfo_exists():
        existing.destroy()

    _ensure_button_styles(app.root)
    events, report_path, load_error = _load_events(app)
    summary = getattr(app, 'run_summary', None) or {}
    records = getattr(app, 'records', None) or []
    total_records = summary.get('records', len(records))
    app_records = summary.get('app_records', summary.get('app_format_candidates', 0))
    qr_written = summary.get('qr_written', summary.get('qr_ready', 0))
    marked = getattr(getattr(app, 'scan', None), 'marked_count', 0)
    if marked:
        events.append(
            {'route': 'qr', 'state': 'SYSTEM_VISIBLE', 'evidence': 'scan_session', 'count': marked}
        )
    highest, has_legacy = _highest_stage(events)

    dialog = tk.Toplevel(app.root)
    app._results_dialog = dialog
    dialog.title('迁移报告与证据')
    dialog.configure(bg=BG)
    dialog.minsize(640, 440)
    dialog.transient(app.root)

    def close_dialog(_event=None):
        if getattr(app, '_results_dialog', None) is dialog:
            app._results_dialog = None
        if dialog.winfo_exists():
            dialog.destroy()

    # Fixed footer first so actions never get clipped at 800x600.
    tk.Frame(dialog, bg=BORDER, height=1).pack(side='bottom', fill='x')
    footer = tk.Frame(dialog, bg=CARD_BG, padx=16, pady=10)
    footer.pack(side='bottom', fill='x')

    def open_confirm():
        if callable(getattr(app, 'confirm_result', None)):
            app.confirm_result()
        else:
            confirm_result(app)

    confirm_btn = ttk.Button(
        footer,
        text='记录核对结果…',
        style='Primary.TButton' if highest < 3 else 'TButton',
        command=open_confirm,
    )
    confirm_btn.pack(side='left')
    if total_records <= 0:
        confirm_btn.state(['disabled'])

    folder_btn = ttk.Button(
        footer,
        text='打开报告文件夹',
        command=lambda: app.open_path(report_path.parent) if report_path is not None else None,
    )
    folder_btn.pack(side='left', padx=(8, 0))
    if report_path is None or not report_path.parent.exists():
        folder_btn.state(['disabled'])

    close_btn = ttk.Button(
        footer,
        text='关闭',
        style='Primary.TButton' if highest >= 3 else 'TButton',
        command=close_dialog,
    )
    close_btn.pack(side='right')

    # Header bar
    header = tk.Frame(dialog, bg=BG, padx=16, pady=12)
    header.pack(fill='x')
    title_col = tk.Frame(header, bg=BG)
    title_col.pack(side='left', fill='x', expand=True)
    tk.Label(
        title_col, text='迁移报告与证据', font=_font(13, 'bold'), bg=BG, fg=TEXT_PRIMARY, anchor='w'
    ).pack(fill='x')
    subtitle_text = (
        f'共 {len(events)} 条迁移记录 · 所有明细均不含明文密码'
        if events
        else '尚未记录手机端迁移结果 · 所有报告均不含明文密码'
    )
    if getattr(app, 'migration_events', None):
        subtitle_text = '含本轮临时核对记录，换批次或退出后清除'
    tk.Label(title_col, text=subtitle_text, font=_font(9), bg=BG, fg=TEXT_SECONDARY, anchor='w').pack(
        fill='x', pady=(2, 0)
    )

    chips = tk.Frame(header, bg=BG)
    chips.pack(side='right')
    for chip_label, chip_val in (
        ('已解析', total_records),
        ('App JSON' if report_path else 'App 候选', app_records),
        ('二维码' if report_path else '可扫码', qr_written),
    ):
        chip = tk.Frame(chips, bg=CARD_BG, highlightthickness=1, highlightbackground=BORDER)
        chip.pack(side='left', padx=(6, 0))
        tk.Label(chip, text=f'{chip_label} ', font=_font(9), bg=CARD_BG, fg=TEXT_SECONDARY).pack(
            side='left', padx=(8, 0), pady=4
        )
        tk.Label(
            chip, text=str(chip_val), font=_font(10, 'bold', mono=True), bg=CARD_BG, fg=TEXT_PRIMARY
        ).pack(side='left', padx=(0, 8), pady=4)

    # 4-stage evidence attainment ladder
    ladder_wrap = tk.Frame(dialog, bg=BG, padx=16)
    ladder_wrap.pack(fill='x', pady=(0, 10))
    ladder_card, ladder_inner = _make_card(ladder_wrap, padx=12, pady=10)
    ladder_card.pack(fill='x')

    steps_row = tk.Frame(ladder_inner, bg=CARD_BG)
    steps_row.pack(fill='x')
    stage_cards = []
    for idx, (_key, title, desc) in enumerate(STAGE_SPECS, 1):
        steps_row.columnconfigure(idx - 1, weight=1, uniform='stage')
        reached = any(_event_stage(e) == idx for e in events)
        if reached:
            s_bg = PRIMARY_SOFT if idx >= 3 else (INFO_BG if idx == 2 else WARN_BG)
            s_border = PRIMARY if idx >= 3 else (INFO_FG if idx == 2 else WARN_BORDER)
            s_title = PRIMARY if idx >= 3 else (INFO_FG if idx == 2 else WARN_FG)
            s_desc = TEXT_SECONDARY
            prefix = '✓ '
        else:
            s_bg, s_border, s_title, s_desc = SUBTLE_BG, BORDER, TEXT_SECONDARY, '#7A8E96'
            prefix = '○ '
        box = tk.Frame(steps_row, bg=s_bg, highlightthickness=1, highlightbackground=s_border)
        box.grid(row=0, column=idx - 1, sticky='nsew', padx=(0 if idx == 1 else 6, 0))
        tk.Label(box, text=prefix + title, font=_font(9, 'bold'), bg=s_bg, fg=s_title, anchor='w').pack(
            fill='x', padx=8, pady=(6, 1)
        )
        tk.Label(box, text=desc, font=_font(8), bg=s_bg, fg=s_desc, anchor='w').pack(
            fill='x', padx=8, pady=(0, 6)
        )
        stage_cards.append(box)

    banner_text, b_bg, b_fg, b_border = _stage_summary_copy(
        events, highest, has_legacy, report_path is not None
    )
    if marked:
        banner_text = f'本轮扫码已手动核对 {marked} 条。扫码标记只在本轮保留，可回到扫码页撤销。'
    if load_error:
        banner_text, b_bg, b_fg, b_border = load_error, ERR_BG, ERR_FG, '#F0C4C1'
    banner = tk.Frame(ladder_inner, bg=b_bg, highlightthickness=1, highlightbackground=b_border)
    banner.pack(fill='x', pady=(8, 0))
    tk.Label(
        banner,
        text=banner_text,
        font=_font(9),
        bg=b_bg,
        fg=b_fg,
        justify='left',
        anchor='w',
        wraplength=650,
    ).pack(fill='x', padx=10, pady=6)

    # Scrollable timeline area
    list_outer = tk.Frame(dialog, bg=BG, padx=16)
    list_outer.pack(fill='both', expand=True, pady=(0, 10))
    canvas = tk.Canvas(list_outer, bg=BG, highlightthickness=0, bd=0, height=200)
    scrollbar = ttk.Scrollbar(list_outer, orient='vertical', command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side='right', fill='y')
    canvas.pack(side='left', fill='both', expand=True)

    timeline = tk.Frame(canvas, bg=BG)
    canvas_window = canvas.create_window((0, 0), window=timeline, anchor='nw')

    def sync_scroll(_event=None):
        canvas.configure(scrollregion=canvas.bbox('all'))

    def sync_width(event):
        canvas.itemconfigure(canvas_window, width=event.width)

    timeline.bind('<Configure>', sync_scroll)
    canvas.bind('<Configure>', sync_width)

    def on_mousewheel(event):
        if not dialog.winfo_exists():
            return
        top_y, bottom_y = canvas.yview()
        if top_y <= 0.0 and bottom_y >= 1.0:
            return
        delta = -1 if event.delta > 0 else 1
        canvas.yview_scroll(delta * 3, 'units')

    dialog.bind('<MouseWheel>', on_mousewheel)

    detail_toggles = []

    if not events:
        empty_card, empty_inner = _make_card(timeline, padx=18, pady=22)
        empty_card.pack(fill='x')
        tk.Label(
            empty_inner,
            text='尚无手机迁移结果',
            font=_font(11, 'bold'),
            bg=CARD_BG,
            fg=TEXT_PRIMARY,
            anchor='w',
        ).pack(fill='x')
        tk.Label(
            empty_inner,
            text='导出的表格、JSON、PDF 或二维码文件仅保存在电脑本地，不代表新手机已保存 Wi-Fi。\n'
            '请先在新手机完成扫码或导入操作，再点击左下角「记录核对结果…」，或在手机端读入导入助手报告。',
            font=_font(9),
            bg=CARD_BG,
            fg=TEXT_SECONDARY,
            justify='left',
            anchor='w',
            wraplength=620,
        ).pack(fill='x', pady=(6, 0))
    else:
        total_events = len(events)
        for display_idx, event in enumerate(reversed(events)):
            seq = total_events - display_idx
            route = event.get('route', '')
            state = event.get('state', 'UNKNOWN')
            evidence = event.get('evidence', '')
            meta = STATE_META.get(state, STATE_META['UNKNOWN'])
            if evidence == 'legacy_helper_report_unverified':
                meta = STATE_META['UNKNOWN']

            card = tk.Frame(timeline, bg=CARD_BG, highlightthickness=1, highlightbackground=BORDER)
            card.pack(fill='x', pady=(0, 8))
            accent_bar = tk.Frame(card, bg=meta['accent'], width=4)
            accent_bar.pack(side='left', fill='y')
            content = tk.Frame(card, bg=CARD_BG, padx=12, pady=10)
            content.pack(side='left', fill='both', expand=True)

            # Row 1: sequence + badge + route + count + timestamp
            row1 = tk.Frame(content, bg=CARD_BG)
            row1.pack(fill='x')
            tk.Label(
                row1, text=f'#{seq}', font=_font(9, 'bold', mono=True), bg=CARD_BG, fg=TEXT_SECONDARY
            ).pack(side='left', padx=(0, 6))
            tk.Label(
                row1,
                text=meta['label'],
                font=_font(9, 'bold'),
                bg=meta['badge_bg'],
                fg=meta['badge_fg'],
                padx=7,
                pady=2,
            ).pack(side='left', padx=(0, 8))
            tk.Label(
                row1,
                text=ROUTE_LABELS.get(route, route or '未知方式'),
                font=_font(10, 'bold'),
                bg=CARD_BG,
                fg=TEXT_PRIMARY,
            ).pack(side='left')
            if 'count' in event and event['count'] is not None:
                tk.Label(
                    row1,
                    text=f"{event['count']} 条",
                    font=_font(9, 'bold'),
                    bg=MUTED_BG,
                    fg=TEXT_PRIMARY,
                    padx=6,
                    pady=1,
                ).pack(side='left', padx=(8, 0))
            tk.Label(
                row1,
                text='本轮扫码' if evidence == 'scan_session' else _format_timestamp(event.get('time')),
                font=_font(9, mono=True),
                bg=CARD_BG,
                fg=TEXT_SECONDARY,
            ).pack(side='right')

            # Row 2: evidence & target metadata
            ev_human = EVIDENCE_LABELS.get(evidence, evidence or '未标注')
            ev_text = f'{ev_human}（{evidence}）' if evidence and ev_human != evidence else ev_human
            if evidence == 'scan_session':
                ev_text = '扫码页手动确认，未验证重连'
            target_raw = event.get('target')
            target_text = sanitize_details(target_raw) if target_raw else '未记录'
            tk.Label(
                content,
                text=f'证据来源：{ev_text}   ·   目标设备：{target_text}',
                font=_font(9),
                bg=CARD_BG,
                fg=TEXT_SECONDARY,
                anchor='w',
                justify='left',
                wraplength=620,
            ).pack(fill='x', pady=(5, 0))

            if evidence == 'legacy_helper_report_unverified':
                warn_strip = tk.Frame(
                    content, bg=ERR_BG, highlightthickness=1, highlightbackground='#F0C4C1'
                )
                warn_strip.pack(fill='x', pady=(6, 0))
                tk.Label(
                    warn_strip,
                    text='旧版助手报告仅展示自报状态，缺少逐条 ID 和批次证据，请勿直接视作已保存。',
                    font=_font(9),
                    bg=ERR_BG,
                    fg=ERR_FG,
                    anchor='w',
                    justify='left',
                    wraplength=600,
                ).pack(fill='x', padx=8, pady=4)

            details = event.get('details')
            if details:
                summary_line = _summarize_details(details)
                detail_bar = tk.Frame(content, bg=CARD_BG)
                detail_bar.pack(fill='x', pady=(6, 0))
                if summary_line:
                    tk.Label(
                        detail_bar,
                        text=summary_line,
                        font=_font(9),
                        bg=SUBTLE_BG,
                        fg=TEXT_PRIMARY,
                        padx=8,
                        pady=3,
                    ).pack(side='left')

                detail_box = tk.Frame(
                    content, bg=SUBTLE_BG, highlightthickness=1, highlightbackground=BORDER
                )
                detail_text_str = _format_detail_text(details)
                line_count = min(11, max(4, detail_text_str.count('\n') + 1))
                text_widget = tk.Text(
                    detail_box,
                    wrap='word',
                    height=line_count,
                    font=_font(9, mono=True),
                    bg=SUBTLE_BG,
                    fg=TEXT_PRIMARY,
                    relief='flat',
                    padx=8,
                    pady=6,
                    borderwidth=0,
                )
                text_scroll = ttk.Scrollbar(detail_box, orient='vertical', command=text_widget.yview)
                text_widget.configure(yscrollcommand=text_scroll.set)
                text_widget.insert('1.0', detail_text_str)
                text_widget.configure(state='disabled')
                text_scroll.pack(side='right', fill='y')
                text_widget.pack(side='left', fill='both', expand=True)

                expanded = {'open': False}

                def toggle_detail(box=detail_box, state_ref=expanded, btn_ref=None):
                    state_ref['open'] = not state_ref['open']
                    if state_ref['open']:
                        box.pack(fill='x', pady=(6, 0))
                        btn_ref.configure(text='收起详情 ▾')
                    else:
                        box.pack_forget()
                        btn_ref.configure(text='展开详情 ▸')
                    dialog.update_idletasks()
                    sync_scroll()

                toggle_btn = ttk.Button(detail_bar, text='展开详情 ▸')
                toggle_btn.configure(
                    command=lambda b=detail_box, s=expanded, bt=toggle_btn: toggle_detail(b, s, bt)
                )
                toggle_btn.pack(side='right')
                detail_toggles.append((toggle_btn, detail_box, text_widget, expanded))

    dialog.highest_stage = highest
    dialog.events_loaded = events
    dialog.detail_toggles = detail_toggles
    dialog.confirm_button = confirm_btn
    dialog.folder_button = folder_btn
    dialog.close_button = close_btn
    dialog.stage_cards = stage_cards

    _place_dialog(dialog, app.root, 736, 536)
    dialog.bind('<Escape>', close_dialog)
    dialog.protocol('WM_DELETE_WINDOW', close_dialog)
    dialog.grab_set()
    dialog.focus_set()
    return dialog
