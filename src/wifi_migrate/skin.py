"""Shared desktop palette and scalable, locally drawn controls."""

import tkinter as tk
from tkinter import ttk, font
from PIL import Image, ImageDraw, ImageTk

BG, PAPER, LINE = '#EEF3F5', '#FFFFFF', '#DBE5E7'
INK, MUTED, FADE = '#142E36', '#556D76', '#789097'
TEAL, MINT, NAV, ACTIVE = '#087F73', '#E3F6F1', '#122D37', '#224650'
WARN = '#9C550E'
FAMILY = 'Microsoft YaHei UI'


def face(size=10, bold=False):
    return (FAMILY, size, 'bold' if bold else 'normal')


def label(parent, text='', size=10, bold=False, color=INK, bg=PAPER, **opts):
    return tk.Label(parent, text=text, font=face(size, bold), fg=color, bg=bg, bd=0, padx=0, pady=0, **opts)


def tile_image(fill, stroke, radius=9):
    img = Image.new('RGBA', (100, 100))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, 99, 99), radius * 4, fill, stroke, 4)
    return img.resize((25, 25), Image.Resampling.LANCZOS)


def glyph(name, color, size=22, bg=None):
    """Keep line weights consistent across Windows display scales."""
    high = 120
    img = Image.new('RGBA', (high, high))
    d = ImageDraw.Draw(img)
    if bg:
        d.rounded_rectangle((0, 0, 119, 119), 32, bg)
    k = 3.35 if bg else 5

    def pts(*values):
        return tuple(round((v - 12) * k + 60) for v in values)

    def line(*v):
        d.line(pts(*v), color, round(k * 1.9), joint='curve')

    def box(x, y, r, b, radius=2):
        d.rounded_rectangle(pts(x, y, r, b), radius * k, outline=color, width=round(k * 1.85))

    if name == 'phone':
        box(5, 1, 19, 23, 3)
        line(10, 19, 14, 19)
    elif name == 'usb':
        box(6, 8, 18, 17, 3)
        line(9, 8, 9, 3, 15, 3, 15, 8)
        line(12, 17, 12, 22)
        line(9, 12, 15, 12)
    elif name == 'desktop':
        box(1, 3, 23, 18)
        line(12, 18, 12, 21)
        line(7, 21, 17, 21)
    elif name == 'demo':
        d.ellipse(pts(2, 2, 22, 22), outline=color, width=round(k * 2))
        d.polygon(pts(10, 7, 10, 17, 17, 12), color)
    elif name == 'qr':
        for x, y in [(2, 2), (14, 2), (2, 14)]:
            box(x, y, x + 8, y + 8, 1)
        line(14, 14, 18, 14, 18, 18, 22, 18)
        line(15, 18, 15, 21, 19, 21)
        line(21, 13, 21, 15)
    elif name == 'file':
        line(4, 20, 4, 4, 5, 3, 13, 3, 19, 9, 19, 20, 18, 21, 5, 21, 4, 20)
        line(13, 3, 13, 9, 19, 9)
        line(8, 13, 15, 13)
        line(8, 17, 13, 17)
    elif name == 'folder':
        line(2, 8, 2, 5, 3, 4, 9, 4, 12, 7, 21, 7, 22, 8, 22, 19, 21, 20, 3, 20, 2, 19, 2, 8)
        line(2, 10, 22, 10)
    elif name == 'check':
        line(4, 12, 10, 18, 21, 6)
    elif name == 'shield':
        line(12, 2, 21, 5, 20, 14, 18, 18, 12, 22, 6, 18, 4, 14, 3, 5, 12, 2)
        line(8, 11, 11, 14, 16, 9)
    elif name == 'help':
        d.ellipse(pts(2, 2, 22, 22), outline=color, width=round(k * 1.8))
        d.arc(pts(9, 6, 16, 13), 185, 455, color, round(k * 1.9))
        line(12, 12, 12, 15)
        d.ellipse(pts(11, 17, 13, 19), color)
    elif name == 'arrow':
        line(9, 5, 16, 12, 9, 19)
    elif name == 'plus':
        line(4, 12, 20, 12)
        line(12, 4, 12, 20)
    elif name == 'search':
        d.ellipse(pts(2, 2, 17, 17), outline=color, width=round(k * 2))
        line(15, 15, 22, 22)
    elif name == 'box':
        box(2, 2, 22, 22, 5)
    elif name in ('checked', 'partial'):
        d.rounded_rectangle(pts(2, 2, 22, 22), 4 * k, fill=color)
        if name == 'checked':
            d.line(pts(6, 12, 10, 16, 18, 8), 'white', round(k * 2), joint='curve')
        else:
            d.line(pts(6, 12, 18, 12), 'white', round(k * 2))
    elif name == 'wifi':
        for radius in (14, 10, 6):
            d.arc(pts(12 - radius, 18 - radius, 12 + radius, 18 + radius), 221, 319, color, round(k * 2.25))
        d.ellipse(pts(10, 16, 14, 20), color)
    else:
        raise ValueError(name)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def icon(widget, name, color=TEAL, size=22, bg=None):
    root = widget._root()
    images = root.ui_images
    key = (name, color, size, bg)
    if key not in images:
        images[key] = ImageTk.PhotoImage(glyph(*key), master=root)
    return images[key]


def style_workbench(root):
    if hasattr(root, 'ui_images'):
        return
    root.ui_images = {}
    root.configure(bg=BG)
    style = ttk.Style(root)
    style.theme_use('clam')
    for name in ('TkDefaultFont', 'TkTextFont', 'TkHeadingFont'):
        font.nametofont(name, root=root).configure(family=FAMILY, size=10)

    # Stretch only the middle pixels of a rounded border, keeping corners crisp.
    def tile(bg, border):
        key = bg, border
        if key not in root.ui_images:
            root.ui_images[key] = ImageTk.PhotoImage(tile_image(bg, border), master=root)
        return root.ui_images[key]

    style.configure(
        '.',
        font='TkDefaultFont',
        background=PAPER,
        foreground=INK,
        bordercolor=LINE,
        lightcolor=PAPER,
        darkcolor=PAPER,
        focuscolor=TEAL,
    )
    style.configure('Page.TFrame', background=BG)
    style.configure('Note.TLabel', foreground=MUTED)
    style.configure('TLabelframe.Label', foreground=INK, font=face(10, True))

    def surface(name, normal, edge, hot, down, fg, base, disabled, weight=False):
        element = name + '.surface'
        style.element_create(
            element,
            'image',
            tile(normal, edge),
            ('disabled', tile(disabled, disabled)),
            ('pressed', tile(down, TEAL)),
            ('focus', tile(hot, '#24AF9B')),
            ('active', tile(hot, TEAL)),
            border=11,
            padding=0,
            sticky='nsew',
        )
        style.layout(
            name,
            [
                (
                    element,
                    {
                        'sticky': 'nsew',
                        'children': [
                            (
                                'Button.padding',
                                {'sticky': 'nsew', 'children': [('Button.label', {'sticky': 'nsew'})]},
                            )
                        ],
                    },
                )
            ],
        )
        style.configure(
            name,
            background=base,
            foreground=fg,
            anchor='center',
            width=0,
            padding=(13, 8),
            font=face(10, weight),
        )
        style.map(
            name,
            foreground=[('disabled', '#879AA1')],
            background=[('disabled', base), ('active', base), ('!disabled', base)],
        )

    surface('TButton', PAPER, LINE, '#F0FBF8', MINT, INK, BG, '#E7EDEE')
    surface('Primary.TButton', TEAL, TEAL, '#099082', '#06695E', PAPER, BG, '#E0E9EA', True)
    surface('White.TButton', PAPER, LINE, '#F0FBF8', MINT, INK, PAPER, '#E7EDEE')
    surface('Solid.TButton', TEAL, TEAL, '#099082', '#06695E', PAPER, PAPER, '#E5EEEE', True)
    surface('Badge.TButton', MINT, '#C2E7DE', '#CFF3E9', MINT, TEAL, PAPER, '#E5EEEE', True)
    surface('Hero.TButton', TEAL, TEAL, '#099082', '#06695E', PAPER, '#DEF5EE', '#D3E9E4', True)
    surface('Quiet.TButton', PAPER, PAPER, '#F3FBF9', MINT, TEAL, PAPER, PAPER)
    surface('Link.TButton', BG, BG, MINT, '#D3F1EA', TEAL, BG, BG)
    surface('Picked.TButton', MINT, TEAL, '#D6F5ED', MINT, TEAL, BG, MINT, True)
    surface('Nav.TButton', NAV, NAV, '#1C3D48', ACTIVE, '#C1D6DA', NAV, NAV)
    surface('Current.TButton', ACTIVE, ACTIVE, '#28535C', ACTIVE, 'white', NAV, ACTIVE, True)
    for n in ('Nav.TButton', 'Current.TButton'):
        style.configure(n, anchor='w', padding=(12, 12), font=face(11, True))
    style.configure('TEntry', padding=(9, 7), fieldbackground=PAPER)
    style.map('TEntry', bordercolor=[('focus', TEAL)])
    style.configure('TCombobox', padding=(9, 7), arrowsize=13, bordercolor='#C6D7DB', arrowcolor=TEAL)
    style.map('TCombobox', fieldbackground=[('readonly', PAPER)])
    line = font.nametofont('TkDefaultFont', root=root).metrics('linespace')
    style.configure(
        'Treeview', rowheight=line + 19, background=PAPER, fieldbackground=PAPER, borderwidth=0, indent=0
    )
    style.layout(
        'Treeview.Item',
        [
            (
                'Treeitem.padding',
                {'sticky': 'nswe', 'children': [('Treeitem.image', {'sticky': '', 'side': 'left'})]},
            )
        ],
    )
    style.configure('Treeview.Item', padding=(5, 0))
    style.layout('Treeview', [('Treeview.treearea', {'sticky': 'nswe'})])
    style.layout(
        'Treeview.Heading',
        [
            ('Treeheading.cell', {'sticky': 'nswe'}),
            (
                'Treeheading.padding',
                {
                    'sticky': 'nswe',
                    'children': [
                        ('Treeheading.image', {'side': 'left', 'sticky': ''}),
                        ('Treeheading.text', {'sticky': 'we'}),
                    ],
                },
            ),
        ],
    )
    style.configure(
        'Treeview.Heading', background='#EDF3F4', foreground=MUTED, padding=(5, 8), font=face(9, True)
    )
    style.map('Treeview', background=[('selected', '#DCF5ED')], foreground=[('selected', '#075D53')])
    style.configure('Vertical.TScrollbar', background='#CFDBDD', troughcolor=PAPER, arrowsize=12)
    style.configure('Horizontal.TProgressbar', background=TEAL, thickness=4)
    root.iconphoto(True, icon(root, 'wifi', PAPER, 64, TEAL))


def card(parent, padding=16):
    border = tk.Frame(parent, bg='#D7E3E5')
    pane = tk.Frame(border, bg=PAPER, highlightthickness=1, highlightbackground=LINE)
    pane.pack(fill='both', expand=True, pady=(0, 2))
    frame = ttk.Frame(pane, padding=padding)
    frame.pack(fill='both', expand=True)
    return border, frame


def popup(button, options):
    # Tk on Windows dispatches the selection *after* tk_popup returns. Keep one
    # menu per anchor until the next open or until its parent is destroyed.
    previous = getattr(button, '_menu', None)
    if previous is not None:
        previous.destroy()
    menu = button._menu = tk.Menu(
        button, tearoff=False, bg=PAPER, fg=INK, activebackground=MINT, activeforeground=TEAL, font=face(10)
    )
    for title, callback in options:
        if not title:
            menu.add_separator()
        else:
            menu.add_command(label=title, command=callback, state='normal' if callback else 'disabled')
    menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())


class ScrollPage(ttk.Frame):
    """Keep actions accessible when device messages wrap or the window is short."""

    def __init__(self, parent, padding=0):
        super().__init__(parent)
        canvas = tk.Canvas(self, bd=0, highlightthickness=0, bg=PAPER, width=1, height=1)
        scrollbar = ttk.Scrollbar(self, orient='vertical', command=canvas.yview)
        canvas.pack(side='left', fill='both', expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        self.body = ttk.Frame(canvas, padding=padding)
        item = canvas.create_window(0, 0, anchor='nw', window=self.body)

        def resize(_):
            canvas.itemconfigure(item, width=canvas.winfo_width())
            canvas.configure(scrollregion=canvas.bbox('all'))
            if self.body.winfo_reqheight() > canvas.winfo_height():
                if not scrollbar.winfo_manager():
                    scrollbar.pack(side='right', fill='y', before=canvas)
            else:
                scrollbar.pack_forget()
                canvas.yview_moveto(0)

        def wheel(e):
            if str(e.widget).startswith(str(self)) and scrollbar.winfo_manager():
                canvas.yview_scroll(-1 if e.delta > 0 else 1, 'units')

        def focus(e):
            if str(e.widget).startswith(str(self.body)) and scrollbar.winfo_manager():
                y = e.widget.winfo_rooty() - canvas.winfo_rooty()
                if y < 0 or y + e.widget.winfo_height() > canvas.winfo_height():
                    canvas.yview_moveto((canvas.canvasy(0) + y - 10) / max(1, self.body.winfo_reqheight()))

        self.body.bind('<Configure>', resize)
        canvas.bind('<Configure>', resize)
        top = self.winfo_toplevel()
        mouse = top.bind('<MouseWheel>', wheel, add='+')
        tab = top.bind('<FocusIn>', focus, add='+')

        def dispose(event):
            top.unbind('<MouseWheel>', mouse)
            top.unbind('<FocusIn>', tab)

        self.bind('<Destroy>', dispose)
