"""File-first landing page. No phone access or backup export on startup."""

import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageDraw, ImageTk

from . import skin
from .adb_runtime import PROJECT
from .skin import PAPER, LINE, INK, MUTED, TEAL, icon, label, glyph

HERO_BG = '#DEF5EE'
HERO_BORDER = '#B6E3D7'
HERO_HOVER_BORDER = '#2AA393'
HERO_SHADOW = '#CBE5DF'
HERO_INK = '#0D3B37'
HERO_MUTED = '#376B66'

CARD_BORDER = '#D4E0E3'
CARD_SHADOW = '#DCE6E9'
CARD_HOVER_BG = '#F7FCFB'
CARD_HOVER_BORDER = '#0E9385'
ARROW_IDLE = '#8CA0A6'


def _rounded_card_image(
    width, height, fill, border, outer_bg, *, radius=14, shadow=None, border_width=1, glow=None
):
    """Render a crisp 2x-supersampled rounded card surface with soft bottom elevation."""
    scale = 2 if width * height < 1000000 else 1
    w, h = max(24, width) * scale, max(24, height) * scale
    r = radius * scale
    bw = max(1, round(border_width * scale))
    pad_bottom = (2 * scale) if shadow else 0
    img = Image.new('RGBA', (w, h), outer_bg)
    d = ImageDraw.Draw(img)
    if shadow:
        d.rounded_rectangle((1, 2 * scale, w - 2, h - 1), r, fill=shadow)
    box = (0, 0, w - 1, h - 1 - pad_bottom)
    d.rounded_rectangle(box, r, fill=fill)
    if glow:
        overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        cx, cy = round(w * 0.78), round((h - pad_bottom) * 0.5)
        r_outer = round(min(w * 0.30, (h - pad_bottom) * 0.78))
        r_inner = round(r_outer * 0.68)
        r_g, g_g, b_g, a_g = glow
        od.ellipse((cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer), fill=(r_g, g_g, b_g, a_g // 2))
        od.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), fill=(r_g, g_g, b_g, a_g))
        mask = Image.new('L', (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, r, fill=255)
        img.paste(Image.alpha_composite(img, overlay), (0, 0), mask)
        d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, r, outline=border, width=bw)
    return img.resize((max(24, width), max(24, height)), Image.Resampling.LANCZOS)


def illustration(width):
    """A folder, Wi-Fi sheet and phone drawn at high resolution for the import panel."""
    img = Image.new('RGBA', (1200, 880))
    d = ImageDraw.Draw(img)
    # Soft layered ambient rings
    d.ellipse((205, 38, 1003, 836), '#CDEFE6')
    d.ellipse((306, 139, 902, 735), '#B8E9DC')
    # Subtle sparkles
    for x, y in [(164, 258), (904, 120), (1014, 582), (344, 760), (536, 96)]:
        d.line((x - 15, y, x + 15, y), '#42AE9C', 7)
        d.line((x, y - 15, x, y + 15), '#42AE9C', 7)
    for x, y, r in [(160, 634, 11), (1044, 372, 9), (268, 144, 9), (854, 774, 8)]:
        d.ellipse((x - r, y - r, x + r, y + r), '#6FC8B7')
    # Grounded soft shadow under phone & folder
    d.ellipse((220, 684, 960, 748), '#A9DFD2')
    # Phone back shadow & body
    d.rounded_rectangle((632, 180, 966, 716), 58, '#82D1C0')
    d.rounded_rectangle((619, 157, 953, 696), 56, '#153C45')
    d.rounded_rectangle((641, 180, 931, 673), 39, '#FCFFFE')
    d.rounded_rectangle((738, 200, 834, 214), 7, '#1B4650')
    wifi = glyph('wifi', TEAL, 200)
    img.alpha_composite(wifi, (685, 248))
    for y, w in [(472, 182), (524, 138), (576, 160)]:
        d.rounded_rectangle((696, y, 696 + w, y + 17), 8, '#C6ECE4')
    # Tilted folder with Wi-Fi document sheet
    sheet = Image.new('RGBA', (610, 590))
    brush = ImageDraw.Draw(sheet)
    brush.rounded_rectangle((48, 200, 548, 537), 37, '#158A7E')
    brush.rounded_rectangle((48, 156, 254, 259), 32, '#158A7E')
    brush.rounded_rectangle((92, 84, 476, 461), 28, '#FFFFFF', '#A9DDD4', 5)
    brush.rounded_rectangle((132, 136, 224, 226), 22, '#FAD074')
    for y, w in [(152, 170), (195, 115), (264, 244)]:
        x0 = 252 if y != 264 else 132
        brush.rounded_rectangle((x0, y, x0 + w, y + 16), 8, '#AEDCD5')
    brush.rounded_rectangle((48, 306, 548, 547), 35, '#076C66')
    brush.rounded_rectangle((48, 287, 548, 529), 35, '#0EA18D')
    brush.rounded_rectangle((98, 349, 236, 365), 8, '#C8FFEC')
    brush.rounded_rectangle((98, 388, 182, 404), 8, '#8BE3CC')
    sheet = sheet.rotate(8, resample=Image.Resampling.BICUBIC)
    img.alpha_composite(sheet, (142, 183))
    # Verification badge with subtle shadow halo
    d.ellipse((568, 534, 773, 739), '#9ED8CA')
    d.ellipse((564, 526, 769, 731), '#FFFFFF')
    d.ellipse((579, 541, 754, 716), '#F9CE6C')
    d.line((630, 628, 659, 657, 713, 599), '#143B45', 18, joint='curve')
    return img.resize((width, round(width * 880 / 1200)), Image.Resampling.LANCZOS)


def _bind_click_and_hover(widgets, on_click, on_enter, on_leave, *, exclude=()):
    excluded = set(exclude)
    for widget in widgets:
        if widget in excluded:
            continue
        widget.configure(cursor='hand2')
        widget.bind('<Button-1>', on_click, add='+')
        widget.bind('<Enter>', on_enter, add='+')
        widget.bind('<Leave>', on_leave, add='+')


def build_home(app, page):
    surface_bg = skin.BG
    top = app.page_heading(page, '导入 Wi-Fi', '选择网络来源，稍后再决定要迁移哪些。')
    app.home_extra = ttk.Frame(top, style='Page.TFrame')
    app.home_extra.pack(side='right')
    app.merge_button = app.action(app.home_extra, '合并其他备份', app.merge_file)
    app.return_button = app.action(app.home_extra, '返回列表  →', app.show_catalog)
    app.return_button.configure(style='Picked.TButton')

    menu = ttk.Frame(page, style='Page.TFrame')
    menu.pack(fill='both', expand=True)
    menu.columnconfigure(0, weight=1)
    menu.rowconfigure(0, weight=1, minsize=178)
    menu.rowconfigure(2, weight=0, minsize=144)

    card_cache = {}

    def get_card_photo(
        key, width, height, fill, border, *, radius=14, shadow=None, border_width=1, glow=None
    ):
        full_key = (key, width, height, skin.BG)
        photo = card_cache.get(full_key)
        if photo is None:
            # Drop superseded sizes while resizing, retaining the two hover states.
            for cached in list(card_cache):
                if cached[0].split('_')[0] == key.split('_')[0] and cached[1:3] != (width, height):
                    del card_cache[cached]
            img = _rounded_card_image(
                width,
                height,
                fill,
                border,
                skin.BG,
                radius=radius,
                shadow=shadow,
                border_width=border_width,
                glow=glow,
            )
            photo = ImageTk.PhotoImage(img, master=page)
            card_cache[full_key] = photo
        return photo

    # --- Hero Import Card ---
    hero = tk.Canvas(menu, bg=surface_bg, highlightthickness=0, bd=0, cursor='hand2', width=1, height=1)
    hero.grid(row=0, column=0, sticky='nsew')
    hero_bg_item = hero.create_image(0, 0, anchor='nw')
    hero_state = {'hover': False, 'size': (0, 0), 'compact': None}

    left = tk.Frame(hero, bg=HERO_BG)
    hero_title = label(left, '打开备份文件', 18, True, HERO_INK, HERO_BG)
    hero_title.pack(anchor='w')
    hero_sub = label(left, 'Android 备份  ·  JSON  ·  CSV  ·  WLAN XML', 10, color=HERO_MUTED, bg=HERO_BG)
    hero_sub.pack(anchor='w', pady=(7, 20))

    action_row = tk.Frame(left, bg=HERO_BG)
    action_row.pack(anchor='w')
    app.pick_button = app.action(action_row, '  选择备份文件', lambda: app.choose_input(preview=True))
    app.pick_button.configure(
        style='Hero.TButton',
        image=icon(action_row, 'folder', PAPER, 18),
        compound='left',
        padding=(20, 11),
    )
    app.drop_hint = label(action_row, '', 10, color=HERO_MUTED, bg=HERO_BG)
    app.drop_hint.pack(side='left', padx=(12, 0))

    left_win = hero.create_window(36, 100, window=left, anchor='w')
    art_item = hero.create_image(500, 100, anchor='center')

    def render_hero_bg():
        w, h = hero_state['size']
        if w < 40 or h < 40:
            return
        hover = hero_state['hover']
        photo = get_card_photo(
            'hero_hover' if hover else 'hero_idle',
            w,
            h,
            HERO_BG,
            HERO_HOVER_BORDER if hover else HERO_BORDER,
            radius=15,
            shadow=HERO_SHADOW,
            border_width=1.5 if hover else 1,
            glow=(255, 255, 255, 42) if hover else (255, 255, 255, 22),
        )
        hero.itemconfigure(hero_bg_item, image=photo)
        hero._bg_photo = photo

    def layout_hero(event=None):
        w = hero.winfo_width()
        h = hero.winfo_height()
        if w < 40 or h < 40:
            if event:
                w, h = event.width, event.height
            if w < 40 or h < 40:
                return
        hero_state['size'] = (w, h)
        compact = w < 720 or h < 230
        if hero_state['compact'] != compact:
            hero_state['compact'] = compact
            hero_title.configure(font=(skin.FAMILY, 16 if compact else 18, 'bold'))
            hero_sub.pack_configure(pady=(5, 14) if compact else (7, 20))
            app.pick_button.configure(padding=(16, 9) if compact else (20, 11))
        render_hero_bg()

        left_pad = 24 if compact else 40
        center_y = (h - 2) // 2
        hero.coords(left_win, left_pad, center_y)
        left_right = left_pad + max(left.winfo_reqwidth(), 270)
        avail_w = w - left_right - (18 if compact else 32)
        art_w = min(344, int(avail_w * 0.92), int((h - 36) * 1.22)) // 8 * 8
        if art_w >= 88:
            if art_w != getattr(hero, '_art_width', None):
                hero._art_width = art_w
                hero._art_photo = ImageTk.PhotoImage(illustration(art_w), master=page)
                hero.itemconfigure(art_item, image=hero._art_photo)
            art_cx = left_right + avail_w // 2
            hero.coords(
                art_item, min(w - art_w // 2 - 20, max(left_right + art_w // 2 + 12, art_cx)), center_y
            )
            hero.itemconfigure(art_item, state='normal')
        else:
            hero.itemconfigure(art_item, state='hidden')

    def hero_click(_event):
        if not app.busy:
            app.pick_button.invoke()

    def hero_enter(_event):
        if not hero_state['hover']:
            hero_state['hover'] = True
            render_hero_bg()

    def hero_leave(event):
        x = hero.winfo_pointerx() - hero.winfo_rootx()
        y = hero.winfo_pointery() - hero.winfo_rooty()
        if 0 <= x < hero.winfo_width() and 0 <= y < hero.winfo_height():
            return
        if hero_state['hover']:
            hero_state['hover'] = False
            render_hero_bg()

    resize_job = None

    def queue_resize(event):
        nonlocal resize_job
        if resize_job is not None:
            hero.after_cancel(resize_job)

        def apply():
            nonlocal resize_job
            resize_job = None
            layout_hero()

        if not getattr(hero, '_bg_photo', None):
            apply()
        else:
            resize_job = hero.after(45, apply)

    hero.bind('<Configure>', queue_resize)
    hero.bind('<Destroy>', lambda e: hero.after_cancel(resize_job) if resize_job else None)
    _bind_click_and_hover(
        (hero, left, hero_title, hero_sub, action_row, app.drop_hint),
        hero_click,
        hero_enter,
        hero_leave,
        exclude=(app.pick_button,),
    )
    app.pick_button.bind('<Enter>', hero_enter, add='+')
    app.pick_button.bind('<Leave>', hero_leave, add='+')

    # --- Secondary Section Label ---
    sub = label(menu, '其他导入方式', 11, True, '#24424B', surface_bg)
    sub.grid(row=1, column=0, sticky='w', pady=(18, 10))

    # --- Three Secondary Source Cards ---
    options = tk.Frame(menu, bg=surface_bg)
    options.grid(row=2, column=0, sticky='nsew')
    options.rowconfigure(0, weight=1)

    cards_meta = []
    choices = [
        (
            'phone',
            '从旧手机导入',
            '通过 USB 获取备份',
            '#E3F1FE',
            '#1E6CB3',
            lambda: app.tabs.select(app.source_page),
        ),
        (
            'desktop',
            '从电脑导入',
            '本机 Wi-Fi 或 XML 目录',
            '#ECEBFE',
            '#6050B3',
            app.open_windows,
        ),
        (
            'demo',
            '试用示例',
            '体验 8 条虚构网络',
            '#FEF0D8',
            '#A15A0C',
            lambda: app.read(PROJECT / 'examples/synthetic-settings.xml', preview=True),
        ),
    ]

    for i, (symbol, title, note, tint, accent, callback) in enumerate(choices):
        options.columnconfigure(i, weight=1, uniform='choices')
        pad = (0 if i == 0 else 6, 0 if i == 2 else 6)
        canvas = tk.Canvas(
            options,
            bg=surface_bg,
            highlightthickness=0,
            bd=0,
            cursor='hand2',
            takefocus=True,
            width=1,
            height=1,
        )
        canvas.grid(row=0, column=i, sticky='nsew', padx=pad)
        if symbol == 'desktop':
            app.windows_anchor = canvas

        bg_item = canvas.create_image(0, 0, anchor='nw')
        body = tk.Frame(canvas, bg=PAPER)
        body_win = canvas.create_window(0, 0, window=body, anchor='nw')

        icon_lg = icon(page, symbol, accent, 38, tint)
        icon_sm = icon(page, symbol, accent, 34, tint)
        arrow_idle = icon(page, 'arrow', ARROW_IDLE, 15)
        arrow_hot = icon(page, 'arrow', TEAL, 24, '#E2F5EF')

        top_bar = tk.Frame(body, bg=PAPER)
        pic = label(top_bar, image=icon_lg, bg=PAPER)
        arrow = label(top_bar, image=arrow_idle, bg=PAPER)
        text_box = tk.Frame(body, bg=PAPER)
        title_lbl = label(text_box, title, 11, True, INK, PAPER, anchor='w', justify='left')
        note_lbl = label(text_box, note, 9, color=MUTED, bg=PAPER, anchor='w', justify='left')
        title_lbl.pack(fill='x')
        note_lbl.pack(fill='x', pady=(4, 0))

        state = {'active': False, 'compact': None, 'size': (0, 0)}
        surfaces = (body, top_bar, pic, arrow, text_box, title_lbl, note_lbl)

        def render_card(
            c=canvas, bi=bg_item, st=state, sfs=surfaces, arr=arrow, ai=arrow_idle, ah=arrow_hot
        ):
            w, h = st['size']
            if w < 30 or h < 30:
                return
            hot = st['active']
            fill = CARD_HOVER_BG if hot else PAPER
            photo = get_card_photo(
                'opt_hot' if hot else 'opt_idle',
                w,
                h,
                fill,
                CARD_HOVER_BORDER if hot else CARD_BORDER,
                radius=12,
                shadow=CARD_SHADOW,
                border_width=1.5 if hot else 1,
            )
            c.itemconfigure(bi, image=photo)
            c._bg_photo = photo
            for widget in sfs:
                widget.configure(bg=fill)
            arr.configure(image=ah if hot else ai)

        def layout_card(
            event,
            c=canvas,
            bw=body_win,
            b=body,
            tb=top_bar,
            p=pic,
            a=arrow,
            tx=text_box,
            tl=title_lbl,
            nl=note_lbl,
            ilg=icon_lg,
            ism=icon_sm,
            st=state,
            rc=render_card,
            original=note,
            idx=i,
        ):
            w, h = event.width, event.height
            if w < 30 or h < 30:
                return
            st['size'] = (w, h)
            compact = h < 120
            if st['compact'] != compact:
                st['compact'] = compact
                for wgt in (tb, tx, p, a):
                    wgt.pack_forget()
                if compact:
                    tb.pack(fill='both', expand=True)
                    p.configure(image=ism)
                    p.pack(side='left', padx=(0, 12))
                    a.pack(side='right', padx=(6, 0))
                    tx.pack(in_=tb, side='left', fill='x', expand=True)
                    tl.configure(font=(skin.FAMILY, 10, 'bold'))
                    nl.pack_configure(pady=(2, 0))
                else:
                    tx.pack_forget()
                    tb.pack(fill='x')
                    p.configure(image=ilg)
                    p.pack(side='left')
                    a.pack(side='right')
                    tx.pack(in_=b, fill='x', pady=(14, 0))
                    tl.configure(font=(skin.FAMILY, 11, 'bold'))
                    nl.pack_configure(pady=(4, 0))
            px = 15 if compact else 20
            dense = c.winfo_fpixels('1i') > 110
            brief = ('USB 备份', '本机或 XML', '8 条虚构网络')
            nl.configure(text=brief[idx] if compact and dense else original)
            content_h = (60 if dense else 48) if compact else (116 if dense else 102)
            py = max(9 if compact else 10, (h - 2 - content_h) // 2)
            inner_w = max(40, w - px * 2)
            inner_h = max(32, h - 2 - py * 2)
            c.coords(bw, px, py)
            c.itemconfigure(bw, width=inner_w, height=inner_h)
            wrap = max(98, inner_w - (78 if compact else 0))
            nl.configure(
                wraplength=wrap, font=(skin.FAMILY, -15) if compact and dense else (skin.FAMILY, 9)
            )
            rc()

        def set_active(flag, c=canvas, st=state, rc=render_card):
            if st['active'] != flag:
                st['active'] = flag
                rc()

        def on_leave(_e, c=canvas, st=state, sa=set_active):
            if c.focus_get() is c:
                return
            x = c.winfo_pointerx() - c.winfo_rootx()
            y = c.winfo_pointery() - c.winfo_rooty()
            if 0 <= x < c.winfo_width() and 0 <= y < c.winfo_height():
                return
            sa(False)

        def invoke(_e=None, cb=callback, panel=canvas):
            if not app.busy:
                app.windows_anchor = panel
                cb()
            return 'break'

        canvas.bind('<Configure>', layout_card)
        canvas.bind('<FocusIn>', lambda _e, sa=set_active: sa(True))
        canvas.bind('<FocusOut>', lambda _e, sa=set_active: sa(False))
        canvas.bind('<Return>', invoke)
        canvas.bind('<space>', invoke)
        _bind_click_and_hover(
            (canvas, *surfaces),
            invoke,
            lambda _e, sa=set_active: sa(True),
            on_leave,
        )
        cards_meta.append((canvas, state, render_card))

    def sync_menu_spacing(event):
        compact = event.height < 420
        sub.grid_configure(pady=(12, 8) if compact else (20, 10))
        menu.rowconfigure(2, minsize=98 if compact else 144)
        if skin.BG != hero.cget('bg'):
            bg = skin.BG
            hero.configure(bg=bg)
            sub.configure(bg=bg)
            options.configure(bg=bg)
            for c, _st, rc in cards_meta:
                c.configure(bg=bg)
                rc()
            render_hero_bg()

    menu.bind('<Configure>', sync_menu_spacing)
    return menu
