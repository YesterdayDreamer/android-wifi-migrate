"""File-first landing page. No phone access or backup export on startup."""

import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageDraw, ImageTk

from .skin import BG, PAPER, LINE, INK, MUTED, TEAL, MINT, icon, label, glyph, face
from .adb_runtime import PROJECT


def illustration(width):
    """A folder, Wi-Fi sheet and phone drawn at high resolution for the import panel."""
    img = Image.new('RGBA', (1200, 880))
    d = ImageDraw.Draw(img)
    d.ellipse((205, 38, 1003, 836), '#CBEEE5')
    d.ellipse((301, 134, 907, 740), '#B3E7D9')
    for x, y in [(160, 258), (902, 118), (1016, 582), (343, 762), (535, 94)]:
        d.line((x - 17, y, x + 17, y), '#39A996', 8)
        d.line((x, y - 17, x, y + 17), '#39A996', 8)
    for x, y, r in [(158, 636, 12), (1046, 371, 10), (266, 142, 10), (854, 775, 9)]:
        d.ellipse((x - r, y - r, x + r, y + r), '#68C5B4')
    d.rounded_rectangle((630, 179, 965, 716), 58, '#7ECFBD')
    d.rounded_rectangle((619, 157, 953, 696), 56, '#173F48')
    d.rounded_rectangle((642, 181, 930, 672), 38, '#FBFEFD')
    d.rounded_rectangle((732, 201, 840, 217), 8, '#173F48')
    wifi = glyph('wifi', TEAL, 202)
    img.alpha_composite(wifi, (684, 249))
    for y, w in [(471, 185), (524, 144), (577, 163)]:
        d.rounded_rectangle((695, y, 695 + w, y + 18), 9, '#C4EAE2')
    sheet = Image.new('RGBA', (610, 590))
    brush = ImageDraw.Draw(sheet)
    brush.rounded_rectangle((48, 200, 548, 537), 37, '#188F83')
    brush.rounded_rectangle((48, 156, 254, 259), 32, '#188F83')
    brush.rounded_rectangle((92, 84, 476, 461), 27, '#FBFFFF', '#A9DCD3', 5)
    brush.rounded_rectangle((132, 136, 224, 226), 22, '#FFD57A')
    for y, w in [(151, 170), (194, 115), (264, 245)]:
        brush.rounded_rectangle(
            (252 if y != 264 else 132, y, (252 if y != 264 else 132) + w, y + 17), 8, '#ACDAD3'
        )
    brush.rounded_rectangle((48, 306, 548, 547), 35, '#086F69')
    brush.rounded_rectangle((48, 287, 548, 529), 35, '#0FA28E')
    brush.rounded_rectangle((98, 349, 236, 366), 8, '#C5FFEB')
    brush.rounded_rectangle((98, 388, 182, 405), 8, '#88E2CA')
    sheet = sheet.rotate(8, resample=Image.Resampling.BICUBIC)
    img.alpha_composite(sheet, (142, 183))
    d.ellipse((564, 526, 769, 731), '#FFFFFF')
    d.ellipse((578, 540, 755, 717), '#FFD478')
    d.line((630, 628, 659, 657, 713, 599), '#163F49', 18, joint='curve')
    return img.resize((width, round(width * 880 / 1200)), Image.Resampling.LANCZOS)


def build_home(app, page):
    top = app.page_heading(page, '导入 Wi-Fi', '选择网络来源，稍后再决定要迁移哪些。')
    app.home_extra = ttk.Frame(top, style='Page.TFrame')
    app.home_extra.pack(side='right')
    app.merge_button = app.action(app.home_extra, '合并其他备份', app.merge_file)
    app.return_button = app.action(app.home_extra, '返回列表  →', app.show_catalog)
    menu = ttk.Frame(page, style='Page.TFrame')
    menu.pack(fill='both', expand=True)
    menu.columnconfigure(0, weight=1)
    menu.rowconfigure(0, weight=3)
    menu.rowconfigure(2, weight=1)
    color = '#DEF5EE'
    hero = tk.Frame(menu, bg=color, highlightbackground='#BFE9DD', highlightthickness=1)
    hero.grid(row=0, column=0, sticky='nsew')
    art = tk.Label(hero, bg=color, bd=0, padx=0, pady=0)
    art.place(relx=0.77, rely=0.5, anchor='center')
    left = tk.Frame(hero, bg=color)
    left.place(relx=0.052, rely=0.5, anchor='w')
    label(left, '打开备份文件', 18, True, '#0E413D', color).pack(anchor='w')
    label(left, 'Android 备份、JSON、CSV、WLAN XML', 10, color='#386B66', bg=color).pack(
        anchor='w', pady=(8, 22)
    )
    row = tk.Frame(left, bg=color)
    row.pack(anchor='w')
    app.pick_button = app.action(row, '  选择备份文件', lambda: app.choose_input(preview=True))
    app.pick_button.configure(
        style='Hero.TButton', image=icon(row, 'folder', PAPER, 19), compound='left', padding=(20, 11)
    )
    app.drop_hint = label(row, '', 10, color='#386B66', bg=color)
    app.drop_hint.pack(side='left', padx=8)
    for widget in (hero, art, left, *left.winfo_children(), app.drop_hint):
        widget.configure(cursor='hand2')
        widget.bind('<Button-1>', lambda _: app.pick_button.invoke())

    def rescale(event):
        width = min(370, event.width * 41 // 100, event.height * 13 // 10) // 8 * 8
        if width < 50 or width == getattr(art, 'size', None):
            return
        art.size = width
        art.image = ImageTk.PhotoImage(illustration(width), master=page)
        art.configure(image=art.image)

    hero.bind('<Configure>', rescale)
    sub = label(menu, '其他导入方式', 11, True, bg=BG)
    sub.grid(row=1, column=0, sticky='w', pady=(22, 12))
    options = tk.Frame(menu, bg=BG)
    options.grid(row=2, column=0, sticky='nsew')
    options.rowconfigure(0, weight=1)
    panels = []
    for i, (symbol, title, note, tint, accent, callback) in enumerate(
        [
            (
                'phone',
                '从旧手机导入',
                '通过 USB 获取备份',
                '#E2F0FE',
                '#236EB4',
                lambda: app.tabs.select(app.source_page),
            ),
            ('desktop', '从电脑导入', '本机 Wi-Fi 或 XML 目录', '#ECEBFD', '#6755B7', app.open_windows),
            (
                'demo',
                '试用示例',
                '体验 8 条虚构网络',
                '#FFF0D6',
                '#9D5A0D',
                lambda: app.read(PROJECT / 'examples/synthetic-settings.xml', preview=True),
            ),
        ]
    ):
        options.columnconfigure(i, weight=1, uniform='choices')
        outer = tk.Frame(
            options,
            bg=PAPER,
            highlightbackground=LINE,
            highlightthickness=1,
            cursor='hand2',
            takefocus=True,
        )
        outer.grid(row=0, column=i, sticky='nsew', padx=((0 if not i else 7), (0 if i == 2 else 7)))
        block = tk.Frame(outer, bg=PAPER)
        block.place(relx=0.09, rely=0.5, anchor='w')
        pic = label(block, image=icon(page, symbol, accent, 39, tint))
        pic.pack(anchor='w', pady=(0, 10))
        label(block, title, 12, True).pack(anchor='w')
        label(block, note, 9, color=MUTED).pack(anchor='w', pady=(5, 0))
        arrow = label(outer, image=icon(page, 'arrow', '#789097', 16))
        arrow.place(relx=0.90, rely=0.23, anchor='center')
        panels.append((pic, arrow))

        def invoke(_, callback=callback, panel=outer):
            if not app.busy:
                app.windows_anchor = panel
                callback()
            return 'break'

        for item in (outer, arrow, block, *block.winfo_children()):
            item.bind('<Button-1>', invoke)
            for event in ('<Enter>', '<FocusIn>'):
                item.bind(event, lambda _, p=outer: p.configure(highlightbackground=TEAL))
            for event in ('<Leave>', '<FocusOut>'):
                item.bind(event, lambda _, p=outer: p.configure(highlightbackground=LINE))
        outer.bind('<Return>', invoke)
        outer.bind('<space>', invoke)

    def resize(event):
        small = event.height < 132
        for pic, arrow in panels:
            if small:
                pic.pack_forget()
                arrow.place_configure(rely=0.5)
            elif not pic.winfo_manager():
                pic.pack(anchor='w', pady=(0, 10), before=pic.master.winfo_children()[1])
                arrow.place_configure(rely=0.23)

    options.bind('<Configure>', resize)
    return menu
