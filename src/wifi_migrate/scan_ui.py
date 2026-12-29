"""On-demand in-memory QR viewer. No run folder, browser or phone access."""

import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from .core import qr_payload, qr_values

INK, MUTED, GREEN = '#142E36', '#556D76', '#087F73'
MINT, RULE = '#E5F6F2', '#DBE5E7'
FONT = 'Microsoft YaHei UI'


class ScanPanel(tk.Frame):
    """A scan session lasts until load() replaces it. Concealing keeps progress."""

    def __init__(self, parent):
        super().__init__(parent, bg='white')
        self.columnconfigure(0, weight=2, uniform='scan')
        self.columnconfigure(1, weight=3, uniform='scan')
        self.rowconfigure(0, weight=1)
        self.tile = tk.Canvas(
            self,
            width=1,
            height=1,
            bg='white',
            takefocus=True,
            highlightthickness=1,
            highlightbackground='white',
            highlightcolor=GREEN,
        )
        self.tile.grid(row=0, column=0, sticky='nsew')
        self.tile.bind('<Configure>', self._draw)
        self.tile.bind('<Button-1>', self._toggle)
        self.tile.bind('<space>', self._toggle)
        self.tile.bind('<Return>', self._toggle)
        self.tile.bind('<Escape>', lambda _: self.conceal())
        self.bind('<Unmap>', lambda _: self.conceal())
        right = tk.Frame(self, bg='white')
        right.grid(row=0, column=1, sticky='ew', padx=(14, 8))
        right.columnconfigure(0, weight=1)

        def label(parent, size=14, color=MUTED, weight='normal'):
            return tk.Label(
                parent, fg=color, bg='white', font=(FONT, -size, weight), anchor='w', padx=0, pady=0
            )

        head = tk.Frame(right, bg='white')
        head.grid(row=0, column=0, sticky='ew')
        self.badge = label(head, 13, GREEN, 'bold')
        self.badge.configure(padx=9, pady=3)
        self.badge.pack(side='left')
        self.position = label(head, 13)
        self.position.pack(side='left', padx=10)
        self.skipped = label(head, 13)
        self.skipped.pack(side='right')
        self.skipped.configure(fg=GREEN, cursor='hand2')
        self.skipped.bind('<Button-1>', self.show_skipped)
        self.skipped.bind('<Return>', self.show_skipped)
        self.name = label(right, 22, INK, 'bold')
        self.name.grid(row=1, column=0, sticky='ew', pady=(9, 0))
        self.security = label(right)
        self.security.grid(row=2, column=0, sticky='ew', pady=(2, 0))
        self.hint = label(right)
        self.hint.grid(row=3, column=0, sticky='ew', pady=(9, 0))
        self.track = tk.Frame(right, bg=RULE, height=5)
        self.track.grid(row=4, column=0, sticky='ew', pady=(13, 6))
        self.fill = tk.Frame(self.track, bg=GREEN)
        self.progress = label(right, 13)
        self.progress.grid(row=5, column=0, sticky='ew')
        bar = tk.Frame(right, bg='white')
        bar.grid(row=6, column=0, sticky='ew', pady=(12, 0))
        self.prev = ttk.Button(bar, text='上一张', width=-1, command=lambda: self._move(-1))
        self.next = ttk.Button(bar, text='下一张', width=-1, command=lambda: self._move(1))
        self.undo = ttk.Button(bar, text='撤销', width=-1, command=self._undo)
        self.mark = ttk.Button(
            bar, text='确认已保存', width=-1, style='Primary.TButton', command=self._mark
        )
        # Some ttk themes apply the image border in addition to the button padding.
        if self.mark.winfo_reqheight() > 40:
            for button in (self.prev, self.next, self.mark, self.undo):
                button.configure(padding=(4, 1))
        self.prev.pack(side='left', padx=(0, 5))
        self.next.pack(side='left')
        self.mark.pack(side='right')
        self.undo.pack(side='right', padx=(0, 6))
        self.load([])

    def load(self, records):
        self._items = []
        self._skipped = 0
        self._omitted = []
        for row in records:
            values, reason = qr_values(row)
            if values is None:
                self._skipped += 1
                self._omitted.append((row['ssid'], reason))
            else:
                self._items.append((row, reason))
        self._index = 0
        self._done = set()
        self._history = []
        self._image = self._photo = None
        self._update()

    @property
    def marked_count(self):
        return len(self._done)

    def show_skipped(self, _=None):
        if not self._omitted:
            return
        self.conceal()
        reasons = {
            'unsupported_security': '需要额外认证，请在手机上手动配置',
            'owe_transition_requires_device_support': '开放与 OWE 混合网络，请在手机上核对',
            'pure_sae_or_owe_requires_device_support': '需要手机支持，请尝试 App 或手动添加',
            'missing_or_masked_key': '密钥缺失或被隐藏，请检查来源备份',
            'unsupported_nul_character': '名称或密码包含无法扫码的字符',
            'generation_failed': '二维码无法生成，请尝试其他迁移方式',
        }
        window = tk.Toplevel(self)
        window.transient(self.winfo_toplevel())
        window.title('无法扫码的网络')
        window.geometry('635x330')
        box = ttk.Frame(window, padding=16)
        box.pack(fill='both', expand=True)
        ttk.Button(box, text='返回扫码', command=window.destroy).pack(
            side='bottom', anchor='e', pady=(8, 0)
        )
        tree = ttk.Treeview(box, columns=('name', 'reason'), show='headings')
        tree.heading('name', text='网络名称', anchor='w')
        tree.heading('reason', text='原因与建议', anchor='w')
        tree.column('reason', width=330)
        scroll = ttk.Scrollbar(box, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        tree.pack(fill='both', expand=True)
        for name, reason in self._omitted:
            tree.insert('', 'end', values=(name, reasons[reason]))
        window.bind('<Escape>', lambda _: window.destroy())
        window.grab_set()

    def conceal(self):
        if self._image is not None:
            self._image = self._photo = None
            self._update()

    def _toggle(self, _event):
        self.tile.focus_set()
        if self._image is not None:
            self.conceal()
        elif self._items:
            self._reveal()
        return 'break'

    def _reveal(self):
        self._image = self._photo = None
        try:
            import qrcode
        except ImportError:
            self._update()
            self.hint.configure(text='缺少 qrcode 依赖，请安装后重试。')
            return
        row = self._items[self._index][0]
        try:
            qr = qrcode.QRCode(box_size=1, border=4, error_correction=qrcode.constants.ERROR_CORRECT_M)
            qr.add_data(qr_payload(row)[0])
            self._image = qr.make_image().get_image()
        except (ValueError, qrcode.exceptions.DataOverflowError):
            # A malformed or oversized payload must not leave the previous code in view.
            self._omitted.append((row['ssid'], 'generation_failed'))
            self._items.pop(self._index)
            self._history = [i if i < self._index else i - 1 for i in self._history if i != self._index]
            self._done = set(self._history)
            self._skipped += 1
            self._index = min(self._index, max(0, len(self._items) - 1))
            self._update()
            self.hint.configure(text='已跳过无法生成二维码的网络，请改用其他方式迁移该条。')
            return
        self._update()

    def _move(self, offset):
        new = self._index + offset
        if 0 <= new < len(self._items):
            self._select(new)

    def _select(self, index):
        self._index = index
        if self._image is None:
            self._update()
        else:
            self._reveal()

    def _mark(self):
        if self._image is None or self._index in self._done:
            return
        self._history.append(self._index)
        self._done.add(self._index)
        if len(self._done) == len(self._items):
            self.conceal()
            return
        while self._index in self._done:
            self._index = (self._index + 1) % len(self._items)
        self._reveal()

    def _undo(self):
        if self._history:
            previous = self._history.pop()
            self._done.remove(previous)
            self._select(previous)

    def _update(self):
        count = len(self._items)
        checked = self._index in self._done
        visible = self._image is not None
        self.tile.configure(cursor='hand2' if count else 'arrow', takefocus=bool(count))
        self.prev.configure(state='normal' if self._index else 'disabled')
        self.next.configure(state='normal' if self._index + 1 < count else 'disabled')
        self.mark.configure(state='normal' if visible and not checked else 'disabled')
        self.undo.configure(state='normal' if self._history else 'disabled')
        self.badge.configure(
            text=('已核对' if checked else '待核对') if count else '暂无二维码',
            bg=MINT if checked else '#EFF4F6',
            fg=GREEN if checked else MUTED,
        )
        self.position.configure(text=f'第 {self._index + 1} / {count} 张' if count else '')
        self.skipped.configure(
            text=f'已跳过 {self._skipped} 条  ›' if self._skipped else '', takefocus=bool(self._skipped)
        )
        if self._done:
            self.fill.place(relwidth=len(self._done) / count, relheight=1)
        else:
            self.fill.place_forget()
        self.progress.configure(text=f'已核对 {len(self._done)} / {count} 张    ·    进度仅在本轮保留')
        if count:
            row, reason = self._items[self._index]
            name = row['ssid'].replace('\r', r'\r').replace('\n', r'\n')
            self.name.configure(text=name, font=(FONT, -16 if len(name) > 21 else -22, 'bold'))
            security = (
                'WPA2 / WPA3  ·  扫码仅兼容 WPA2'
                if reason == 'wpa2_compatibility_only'
                else ' / '.join(row['security'])
            )
            self.security.configure(text=security + ('  ·  隐藏网络' if row['hidden'] else ''))
            if len(self._done) == count:
                help_text = '本轮已全部核对，可在手机上测试自动重连。'
            elif visible:
                help_text = '用手机扫码，核对系统已保存列表后再确认。'
            else:
                help_text = '二维码可能包含密码，请在安全环境中显示。'
        else:
            self.name.configure(text='没有可扫码的网络', font=(FONT, -22, 'bold'))
            self.security.configure(text='请检查认证方式和密钥，或更换迁移方式。')
            help_text = '未勾选网络时，请先返回列表选择。' if not self._skipped else ''
        self.hint.configure(text=help_text)
        self._draw()

    def _draw(self, _event=None):
        canvas = self.tile
        canvas.delete('all')
        cx, cy = canvas.winfo_width() // 2, canvas.winfo_height() // 2
        side = 2 * min(cx, cy) - 8
        if side < 64:
            return
        if self._image is not None:
            modules = self._image.width
            size = max(1, (side - 22) // modules) * modules
            if self._photo is None or self._photo.width() != size:
                image = self._image.resize((size, size), Image.Resampling.NEAREST)
                self._photo = ImageTk.PhotoImage(image, master=canvas)
            canvas.create_image(cx, cy - 11, image=self._photo)
            canvas.create_text(cx, cy + size // 2 + 2, text='点击二维码隐藏', fill=MUTED, font=(FONT, -13))
            return
        edge = min(side // 2, 148)
        canvas.create_rectangle(
            cx - edge, cy - edge, cx + edge, cy + edge, fill='#F3FAF8', outline='#D1EBE5'
        )
        center = cy - 20
        for dx in (-1, 1):
            for dy in (-1, 1):
                x, y = cx + dx * 31, center + dy * 31
                canvas.create_line(
                    x - dx * 14, y, x, y, x, y - dy * 14, width=3, fill=GREEN, capstyle='round'
                )
        canvas.create_arc(
            cx - 10,
            center - 17,
            cx + 10,
            center + 4,
            start=0,
            extent=180,
            outline=GREEN,
            style='arc',
            width=3,
        )
        canvas.create_rectangle(cx - 14, center - 5, cx + 14, center + 15, fill=GREEN, outline='')
        canvas.create_oval(cx - 2, center + 1, cx + 2, center + 6, fill='white', outline='')
        canvas.create_line(cx, center + 4, cx, center + 9, fill='white', width=2)
        canvas.create_text(
            cx,
            cy + 40,
            text='点击显示二维码' if self._items else '暂无可用二维码',
            fill=GREEN,
            font=(FONT, -15, 'bold'),
        )
