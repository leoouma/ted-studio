"""TED Studio: a light desktop editor and builder for PES 2021 team files (.ted)."""
import csv
import json
import os
import queue
import sys
import threading
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter import font as tkfont

from .tedcore import (NATIVE, Ted, Player, POS, POSG, GROUP_NAMES, MAX_PLAYERS, FIRST_NEW_ID, validate, scan_ids,
                      read_roster, parse_pasted, unmask, mask, TED_SIZE)
from . import batch
from . import fields as F
from . import kitsui
from . import tooltips as TT
from . import i18n
from .i18n import _

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.dirname(APP_DIR)
CONFIG_PATH = os.path.join(APP_DIR, 'teams_config.json')
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
SETTINGS_PATH = os.path.join(APP_DIR, 'settings.json')

# ---------------------------------------------------------------- palette
PALETTES = {
    'light': dict(BG='#F4F5F9', CARD='#FFFFFF', FIELD='#FFFFFF', BORDER='#E3E6EE', TEXT='#161A23', MUTED='#6B7280',
                  SUBTLE='#9AA1AE', ACCENT='#0E7C66', ACCENT_D='#0A5F4E', ACCENT_L='#E5F3EF', ACCENT_DIS='#9CC9BE',
                  SEL='#D6EEE7', WARN='#B45309', ERR='#B42318', OK='#15803D', GOLD='#A16207',
                  PITCH='#1F7A4D', PITCH_L='#238757', HOVER='#F1F3F7', PRESSED='#E9ECF2', HOVER_BORDER='#CBD2DE',
                  DANGER_L='#FDECEA', ROW_ALT='#FAFBFD', HEAD_HOVER='#F3F5F8', PREVIEW_BG='#F6F7F9',
                  CODE_BG='#0F172A', CODE_FG='#D1FAE5', TIP_BG='#161A23', TIP_FG='#FFFFFF', LOGO_BG='#FFFFFF'),
    'dark': dict(BG='#0F1218', CARD='#171B23', FIELD='#11151C', BORDER='#2A303C', TEXT='#E6E9EF', MUTED='#9AA3B2',
                 SUBTLE='#6E7789', ACCENT='#13937A', ACCENT_D='#0E7C66', ACCENT_L='#173A33', ACCENT_DIS='#2B5249',
                 SEL='#1E4A40', WARN='#F59E0B', ERR='#F87171', OK='#4ADE80', GOLD='#FACC15',
                 PITCH='#1B6B44', PITCH_L='#1F774C', HOVER='#202633', PRESSED='#272E3C', HOVER_BORDER='#3A4252',
                 DANGER_L='#3B2023', ROW_ALT='#1B2029', HEAD_HOVER='#202633', PREVIEW_BG='#1E232D',
                 CODE_BG='#0A0D13', CODE_FG='#C7F9DA', TIP_BG='#E6E9EF', TIP_FG='#111318', LOGO_BG='#E9ECF1'),
}
MODE = 'light'


def apply_palette(mode):
    """Make the colours of `mode` the module's colours (widgets built afterwards use them)."""
    global MODE
    MODE = mode if mode in PALETTES else 'light'
    globals().update(PALETTES[MODE])
    TT.BG, TT.FG = PALETTES[MODE]['TIP_BG'], PALETTES[MODE]['TIP_FG']


apply_palette('light')

if sys.platform == 'win32':
    FONT, FONT_SB = 'Segoe UI', 'Segoe UI Semibold'
else:
    FONT, FONT_SB = 'DejaVu Sans', 'DejaVu Sans'


def load_settings():
    try:
        with open(SETTINGS_PATH, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(s):
    try:
        with open(SETTINGS_PATH, 'w', encoding='utf-8') as f:
            json.dump(s, f, indent=2)
    except Exception:
        pass


def load_cfg():
    try:
        if not os.path.exists(CONFIG_PATH) and os.path.exists(CONFIG_PATH.replace('.json', '.example.json')):
            return batch.load_config(CONFIG_PATH.replace('.json', '.example.json'))
        return batch.load_config(CONFIG_PATH)
    except Exception:
        return {'reference_folder': '', 'output_folder': '', 'roster': '', 'suffix': '', 'teams': [],
                'special_players': {}, 'league_cap': 73, 'manual_ids': {}, 'registry': '', 'copy_ceds': True}


def rpath(p):
    if not p:
        return ''
    return p if os.path.isabs(p) else os.path.join(ROOT_DIR, p)


# ---------------------------------------------------------------- styling
def setup_style(root):
    st = ttk.Style(root)
    st.theme_use('clam')
    root.configure(bg=BG)
    root.option_add('*TCombobox*Listbox.font', (FONT, 10))
    root.option_add('*TCombobox*Listbox.selectBackground', ACCENT)
    root.option_add('*TCombobox*Listbox.background', FIELD)
    root.option_add('*TCombobox*Listbox.foreground', TEXT)
    root.option_add('*TCombobox*Listbox.selectForeground', '#FFFFFF')
    for w in ('Text', 'Listbox', 'Entry'):
        root.option_add('*%s.background' % w, FIELD)
        root.option_add('*%s.foreground' % w, TEXT)
        root.option_add('*%s.insertBackground' % w, TEXT)
        root.option_add('*%s.selectBackground' % w, SEL)
        root.option_add('*%s.selectForeground' % w, TEXT)
        root.option_add('*%s.highlightBackground' % w, BORDER)
    root.option_add('*Menu.background', CARD)
    root.option_add('*Menu.foreground', TEXT)
    root.option_add('*Menu.activeBackground', ACCENT_L)
    root.option_add('*Menu.activeForeground', TEXT)
    root.option_add('*Toplevel.background', BG)
    st.configure('.', background=BG, foreground=TEXT, font=(FONT, 10), bordercolor=BORDER,
                 focuscolor=ACCENT, lightcolor=BORDER, darkcolor=BORDER, troughcolor=BG)
    st.configure('Card.TFrame', background=CARD)
    st.configure('Bar.TFrame', background=CARD)
    st.configure('TLabel', background=BG, foreground=TEXT)
    st.configure('Card.TLabel', background=CARD, foreground=TEXT)
    st.configure('Muted.TLabel', background=CARD, foreground=MUTED, font=(FONT, 9))
    st.configure('Cap.TLabel', background=CARD, foreground=SUBTLE, font=(FONT_SB, 8))
    st.configure('Title.TLabel', background=CARD, foreground=TEXT, font=(FONT_SB, 17))
    st.configure('H2.TLabel', background=CARD, foreground=TEXT, font=(FONT_SB, 11))
    st.configure('Brand.TLabel', background=CARD, foreground=TEXT, font=(FONT_SB, 14))
    st.configure('BrandSub.TLabel', background=CARD, foreground=MUTED, font=(FONT, 9))
    st.configure('Status.TLabel', background=CARD, foreground=MUTED, font=(FONT, 9), padding=(14, 5))
    st.configure('TButton', background=CARD, foreground=TEXT, bordercolor=BORDER, padding=(12, 6),
                 relief='flat', font=(FONT, 10))
    st.map('TButton', background=[('pressed', PRESSED), ('active', HOVER)], foreground=[('disabled', SUBTLE)],
           bordercolor=[('focus', ACCENT), ('active', HOVER_BORDER)])
    st.configure('Accent.TButton', background=ACCENT, foreground='white', bordercolor=ACCENT,
                 font=(FONT_SB, 10), padding=(14, 6))
    st.map('Accent.TButton', background=[('pressed', ACCENT_D), ('active', ACCENT_D), ('disabled', ACCENT_DIS)],
           bordercolor=[('active', ACCENT_D)], foreground=[('disabled', 'white')])
    st.configure('TMenubutton', background=CARD, foreground=TEXT, bordercolor=BORDER, padding=(12, 6),
                 arrowcolor=MUTED, relief='flat')
    st.map('TMenubutton', background=[('active', HOVER)])
    st.configure('Ghost.TButton', background=CARD, foreground=ACCENT, bordercolor=CARD, padding=(8, 4))
    st.map('Ghost.TButton', background=[('active', ACCENT_L)], bordercolor=[('active', ACCENT_L)])
    st.configure('Danger.TButton', background=CARD, foreground=ERR, bordercolor=BORDER, padding=(12, 6))
    st.map('Danger.TButton', background=[('active', DANGER_L)])
    st.configure('TEntry', fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT, bordercolor=BORDER, lightcolor=BORDER,
                 padding=(6, 4))
    st.map('TEntry', bordercolor=[('focus', ACCENT)], lightcolor=[('focus', ACCENT)],
           fieldbackground=[('disabled', BG)], foreground=[('disabled', SUBTLE)])
    st.configure('TSpinbox', fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT, bordercolor=BORDER,
                 lightcolor=BORDER, padding=(6, 3), arrowsize=12, background=CARD, arrowcolor=MUTED)
    st.map('TSpinbox', bordercolor=[('focus', ACCENT)], lightcolor=[('focus', ACCENT)])
    st.configure('TCombobox', fieldbackground=FIELD, background=CARD, foreground=TEXT, insertcolor=TEXT,
                 bordercolor=BORDER, lightcolor=BORDER, padding=(6, 3), arrowsize=12, arrowcolor=MUTED)
    st.map('TCombobox', bordercolor=[('focus', ACCENT)],
           fieldbackground=[('readonly', FIELD), ('disabled', BG)],
           selectbackground=[('readonly', FIELD)], selectforeground=[('readonly', TEXT)],
           foreground=[('disabled', SUBTLE)], background=[('active', HOVER)])
    st.configure('TCheckbutton', background=CARD, foreground=TEXT)
    st.map('TCheckbutton', background=[('active', CARD)], indicatorcolor=[('selected', ACCENT), ('!selected', FIELD)],
           foreground=[('disabled', SUBTLE)])
    st.configure('TRadiobutton', background=CARD, foreground=TEXT)
    st.map('TRadiobutton', background=[('active', CARD)], indicatorcolor=[('selected', ACCENT), ('!selected', FIELD)],
           foreground=[('disabled', SUBTLE)])
    st.configure('Treeview', background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=28,
                 bordercolor=BORDER, lightcolor=CARD, darkcolor=CARD, font=(FONT, 10))
    st.map('Treeview', background=[('selected', SEL)], foreground=[('selected', TEXT)])
    st.configure('Treeview.Heading', background=CARD, foreground=MUTED, font=(FONT_SB, 9), relief='flat',
                 bordercolor=BORDER, lightcolor=CARD, darkcolor=BORDER, padding=(6, 6))
    st.map('Treeview.Heading', background=[('active', HEAD_HOVER)])
    st.configure('Side.Treeview', rowheight=44, font=(FONT, 10), bordercolor=CARD)
    st.layout('Side.Treeview', [('Treeview.treearea', {'sticky': 'nswe'})])
    st.configure('TNotebook', background=BG, borderwidth=0, tabmargins=(0, 6, 0, 0))
    st.configure('TNotebook.Tab', background=BG, foreground=MUTED, padding=(16, 8), borderwidth=0,
                 font=(FONT_SB, 10))
    st.map('TNotebook.Tab', background=[('selected', CARD)], foreground=[('selected', ACCENT)],
           lightcolor=[('selected', CARD)], bordercolor=[('selected', BORDER)])
    st.configure('Vertical.TScrollbar', background=BG, troughcolor=CARD, bordercolor=CARD, arrowcolor=SUBTLE,
                 lightcolor=BG, darkcolor=BG, gripcount=0, arrowsize=11)
    st.map('Vertical.TScrollbar', background=[('active', HOVER)])
    st.configure('Horizontal.TScrollbar', background=BG, troughcolor=CARD, bordercolor=CARD, arrowcolor=SUBTLE,
                 lightcolor=BG, darkcolor=BG, gripcount=0, arrowsize=11)
    st.configure('Horizontal.TProgressbar', background=ACCENT, troughcolor=ACCENT_L, bordercolor=ACCENT_L,
                 lightcolor=ACCENT, darkcolor=ACCENT)
    st.configure('TLabelframe', background=CARD, bordercolor=BORDER)
    st.configure('TLabelframe.Label', background=CARD, foreground=MUTED, font=(FONT_SB, 9))
    st.configure('Toggle.TButton', background=CARD, foreground=MUTED, bordercolor=BORDER, padding=(6, 3),
                 font=(FONT, 13))
    st.map('Toggle.TButton', background=[('pressed', PRESSED), ('active', HOVER)], foreground=[('active', TEXT)])
    st.configure('Toggle.TMenubutton', background=CARD, foreground=MUTED, bordercolor=BORDER, padding=(10, 6),
                 arrowcolor=MUTED, font=(FONT, 9))
    st.map('Toggle.TMenubutton', background=[('active', HOVER)], foreground=[('active', TEXT)])
    return st


def card(parent, **kw):
    """White card with 1px border."""
    outer = tk.Frame(parent, bg=BORDER, bd=0, highlightthickness=0)
    inner = ttk.Frame(outer, style='Card.TFrame', **kw)
    inner.pack(fill='both', expand=True, padx=1, pady=1)
    return outer, inner


CHIP_TIPS = {
    'n': 'Players in the squad. A PES 2021 team holds at most 40.',
    'OVR': 'Team rating: the average rating of the whole squad (all positions).',
    'G': 'Average rating of the goalkeepers.', 'D': 'Average rating of the defenders.',
    'M': 'Average rating of the midfielders.', 'F': 'Average rating of the forwards.',
    'v': 'Result of the checks. Open the Validation tab for details.',
}


class StatChip(tk.Frame):
    def __init__(self, parent, label, color=TEXT):
        super().__init__(parent, bg=CARD, highlightthickness=1, highlightbackground=BORDER, bd=0)
        self.cap = tk.Label(self, text=_(label).upper(), bg=CARD, fg=SUBTLE, font=(FONT_SB, 8))
        self.cap.pack(anchor='w', padx=10, pady=(5, 0))
        self.val = tk.Label(self, text='–', bg=CARD, fg=color, font=(FONT_SB, 14))
        self.val.pack(anchor='w', padx=10, pady=(0, 4))

    def set(self, v, color=None):
        self.val.config(text=v)
        if color:
            self.val.config(fg=color)


def rating_color(r):
    if r >= 72:
        return GOLD
    if r >= 68:
        return ACCENT
    if r < 58:
        return MUTED
    return TEXT


# ---------------------------------------------------------------- main window
class App(tk.Tk):
    def __init__(self, carry=None):
        self.settings = load_settings()
        apply_palette(self.settings.get('theme', 'light'))
        i18n.load(self.settings.get('language', 'en'))
        i18n.install()
        super().__init__()
        self._carry = None
        self.title('TED Studio')
        self._set_icon()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry('%dx%d+%d+%d' % (min(1360, sw - 40), min(860, sh - 80), max(0, (sw - min(1360, sw - 40)) // 2), 10))
        self.minsize(1080, 660)
        if sh < 820 and sys.platform == 'win32':
            self.state('zoomed')
        setup_style(self)
        TT.install(self)
        self.cfg = load_cfg()
        self.team = None
        self.season_dir = None
        self.season_files = []
        self.sel_index = None
        self._season_ids = None
        self.auto_lineup = tk.BooleanVar(value=self.settings.get('auto_lineup', True))
        self.status = tk.StringVar(value=_('Ready · ' + ('%s engine active' % NATIVE if NATIVE else 'pure Python engine (Rust module not found)')))
        self._build()
        self.protocol('WM_DELETE_WINDOW', self.on_close)
        self.bind_all('<Control-s>', lambda e: self.save())
        self.bind_all('<Control-o>', lambda e: self.open_ted())
        if carry:
            self._restore(carry)
            return
        start = self.settings.get('season_dir') or rpath(self.cfg.get('output_folder'))
        if start and os.path.isdir(start):
            self.open_season(start)
        self.render_team()

    # ------------------------------------------------------------ language and colour mode
    def set_language(self, code):
        if code == i18n.language():
            return
        self.settings['language'] = code
        save_settings(self.settings)
        self.rebuild()

    def toggle_theme(self):
        self.settings['theme'] = 'light' if MODE == 'dark' else 'dark'
        save_settings(self.settings)
        self.rebuild()

    def rebuild(self):
        """Build the window again (new language or colours), keeping the open team and its edits."""
        carry = dict(team=self.team, season_dir=self.season_dir, sel=self.sel_index, geom=self.geometry(),
                     zoomed=self.state() == 'zoomed')
        try:
            carry['tab'] = self.nb.index('current')
        except Exception:
            carry['tab'] = 0
        from . import texui
        texui.ConverterWindow._inst = None
        self._carry = carry
        self.destroy()

    def _restore(self, c):
        if c.get('zoomed'):
            try:
                self.state('zoomed')
            except Exception:
                self.geometry(c['geom'])
        elif c.get('geom'):
            self.geometry(c['geom'])
        if c.get('season_dir') and os.path.isdir(c['season_dir']):
            self.open_season(c['season_dir'])
        self.team = c.get('team')
        if self.team is not None:
            self.render_team()
            self.targets_reset()
            if self.team.path and self.side_tree.exists(self.team.path):
                self.side_tree.selection_set(self.team.path)
                self.side_tree.see(self.team.path)
            sel = c.get('sel')
            if sel is not None and self.tree.exists(str(sel)):
                self.tree.selection_set(str(sel))
                self.tree.see(str(sel))
        else:
            self.render_team()
        try:
            self.nb.select(c.get('tab', 0))
        except Exception:
            pass
        self.toast(_('Language: {0} · {1} mode').format(dict(i18n.LANGS)[i18n.language()],
                                                        _('Dark') if MODE == 'dark' else _('Light')))

    def open_converter(self, files=()):
        from . import texui
        texui.ConverterWindow.open(self, files)

    def _set_icon(self):
        """Window, taskbar and Alt-Tab icon (dialogs inherit it)."""
        try:
            self._icon_imgs = [tk.PhotoImage(master=self, file=os.path.join(ASSETS, f))
                               for f in ('icon_256.png', 'icon_48.png', 'icon_32.png')]
            self.iconphoto(True, *self._icon_imgs)
        except Exception:
            pass
        if sys.platform == 'win32':
            try:
                self.iconbitmap(default=os.path.join(ASSETS, 'icon.ico'))
            except Exception:
                pass

    # ------------------------------------------------------------ layout
    def _build(self):
        top = ttk.Frame(self, style='Bar.TFrame')
        top.pack(fill='x')
        tk.Frame(self, bg=BORDER, height=1).pack(fill='x')
        brand = ttk.Frame(top, style='Bar.TFrame')
        brand.pack(side='left', padx=18, pady=7)
        try:
            self._logo_img = tk.PhotoImage(master=self, file=os.path.join(
                ASSETS, 'icon_48.png' if self.winfo_fpixels('1i') > 120 else 'icon_32.png'))
            logo = tk.Label(brand, image=self._logo_img, bg=CARD, bd=0)
        except Exception:
            logo = tk.Canvas(brand, width=30, height=30, bg=CARD, highlightthickness=0)
            logo.create_oval(2, 2, 28, 28, fill=ACCENT, outline='')
            logo.create_text(15, 15, text='T', fill='white', font=(FONT_SB, 12))
        logo.pack(side='left', padx=(0, 10))
        tb = ttk.Frame(brand, style='Bar.TFrame')
        tb.pack(side='left')
        ttk.Label(tb, text='TED Studio', style='Brand.TLabel').pack(anchor='w')
        ttk.Label(tb, text='PES 2021 team file editor & builder', style='BrandSub.TLabel').pack(anchor='w')
        acts = ttk.Frame(top, style='Bar.TFrame')
        acts.pack(side='right', padx=18)
        ttk.Button(acts, text='Batch build season…', style='Accent.TButton', command=self.open_batch).pack(side='right', padx=(8, 0))
        ttk.Button(acts, text='Open .ted…', command=self.open_ted).pack(side='right', padx=(8, 0))
        ttk.Button(acts, text='Open season folder…', command=self.choose_season).pack(side='right')
        ttk.Button(acts, text='Textures…', command=self.open_converter).pack(side='right', padx=(0, 8))
        mb = ttk.Menubutton(acts, text='Tools')
        menu = tk.Menu(mb, tearoff=0, bg=CARD, fg=TEXT, activebackground=ACCENT_L, activeforeground=TEXT,
                       font=(FONT, 10), bd=0)
        menu.add_command(label='Texture converter (PNG / DDS / FTEX)…', command=self.open_converter)
        menu.add_separator()
        menu.add_command(label='Paste a squad into this team…', command=self.paste_squad)
        menu.add_command(label='Update nationalities for the whole season…', command=self.season_nationalities)
        menu.add_command(label='Export team as JSON…', command=self.export_json)
        menu.add_separator()
        menu.add_command(label='Decrypt a .ted (for hex editors)…', command=lambda: self.crypt(False))
        menu.add_command(label='Encrypt a decrypted .ted…', command=lambda: self.crypt(True))
        mb['menu'] = menu
        mb.pack(side='right', padx=(0, 8))
        # colour mode and language
        self.theme_btn = ttk.Button(acts, text='☾' if MODE == 'light' else '☀', style='Toggle.TButton', width=2,
                                    command=self.toggle_theme)
        self.theme_btn.pack(side='right', padx=(0, 8))
        TT.tip(self.theme_btn, 'Dark mode' if MODE == 'light' else 'Light mode')
        lm = ttk.Menubutton(acts, text=i18n.language().upper(), style='Toggle.TMenubutton', width=3)
        lmenu = tk.Menu(lm, tearoff=0, bg=CARD, fg=TEXT, activebackground=ACCENT_L, activeforeground=TEXT,
                        font=(FONT, 10), bd=0)
        self.v_lang = tk.StringVar(value=i18n.language())
        for code, name in i18n.LANGS:
            lmenu.add_radiobutton(label=name, value=code, variable=self.v_lang,
                                  command=lambda c=code: self.set_language(c))
        lm['menu'] = lmenu
        lm.pack(side='right', padx=(0, 8))
        TT.tip(lm, 'Language of the program: English, Español, Français or Português.')

        body = ttk.Frame(self)
        body.pack(fill='both', expand=True)
        self._body = body

        # sidebar
        side = ttk.Frame(body, style='Card.TFrame', width=260)
        side.pack(side='left', fill='y')
        side.pack_propagate(False)
        tk.Frame(body, bg=BORDER, width=1).pack(side='left', fill='y')
        ttk.Label(side, text='SEASON', style='Cap.TLabel').pack(anchor='w', padx=16, pady=(16, 2))
        self.season_lbl = ttk.Label(side, text='No folder open', style='H2.TLabel', wraplength=228)
        self.season_lbl.pack(anchor='w', padx=16)
        self.filter = tk.StringVar()
        self.filter.trace_add('write', lambda *a: self.fill_sidebar())
        fe = ttk.Entry(side, textvariable=self.filter)
        fe.pack(fill='x', padx=14, pady=(12, 8))
        self._placeholder(fe, self.filter, 'Filter teams…')
        sf = ttk.Frame(side, style='Card.TFrame')
        sf.pack(fill='both', expand=True, padx=(6, 0))
        self.side_tree = ttk.Treeview(sf, style='Side.Treeview', show='tree', selectmode='browse')
        self.side_tree.column('#0', width=230)
        sb = ttk.Scrollbar(sf, orient='vertical', command=self.side_tree.yview)
        self.side_tree.configure(yscrollcommand=sb.set)
        self.side_tree.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        self.side_tree.bind('<<TreeviewSelect>>', self.on_side_select)
        TT.tip(self.side_tree, 'Teams in the season folder. Click one to open it.')
        TT.tip(fe, 'Type part of a team name to filter the list.')
        self.side_count = ttk.Label(side, text='', style='Muted.TLabel')
        self.side_count.pack(anchor='w', padx=16, pady=10)

        # main
        main = ttk.Frame(body)
        main.pack(side='left', fill='both', expand=True, padx=18, pady=12)

        hc_outer, hc = card(main)
        hc_outer.pack(fill='x')
        row = ttk.Frame(hc, style='Card.TFrame')
        row.pack(fill='x', padx=18, pady=(12, 0))
        self.badge_lbl = tk.Label(row, bg=CARD, bd=0, cursor='hand2')
        self.badge_lbl.grid(row=0, column=0, rowspan=2, sticky='w', padx=(0, 12))
        self.badge_lbl.bind('<Button-1>', lambda e: self.nb.select(self.tab_team))
        TT.tip(self.badge_lbl, 'Club badge. Click to change it on the Team & set pieces tab.')
        self._badge_img = None
        row.columnconfigure(1, weight=1)
        self.team_title = ttk.Label(row, text='No team loaded', style='Title.TLabel')
        self.team_title.grid(row=0, column=1, sticky='w')
        btns = ttk.Frame(row, style='Card.TFrame')
        btns.grid(row=0, column=2, sticky='e')
        self.save_btn = ttk.Button(btns, text='Save', style='Accent.TButton', command=self.save)
        self.save_btn.pack(side='right', padx=(6, 0))
        ttk.Button(btns, text='Save as…', command=self.save_as).pack(side='right', padx=(6, 0))
        ttk.Button(btns, text='Revert', command=self.revert).pack(side='right', padx=(6, 0))
        ttk.Button(btns, text='Export CSV', command=self.export_csv).pack(side='right', padx=(6, 0))
        ttk.Button(btns, text='Import roster…', command=self.import_roster).pack(side='right')
        self.team_meta = ttk.Label(row, text='Open a season folder or a .ted file to begin.', style='Muted.TLabel')
        self.team_meta.grid(row=1, column=1, columnspan=2, sticky='w')

        f2 = tk.Frame(hc, bg=CARD)
        f2.pack(fill='x', padx=18, pady=(10, 14))
        ef = ttk.Frame(f2, style='Card.TFrame')
        ef.pack(side='left', anchor='s', padx=(0, 14))
        ttk.Label(ef, text='Team name', style='Muted.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Label(ef, text='Short', style='Muted.TLabel').grid(row=0, column=1, sticky='w', padx=(8, 0))
        self.v_tname, self.v_tshort = tk.StringVar(), tk.StringVar()
        e1 = ttk.Entry(ef, textvariable=self.v_tname, width=24)
        e1.grid(row=1, column=0, sticky='w')
        e2 = ttk.Entry(ef, textvariable=self.v_tshort, width=5)
        e2.grid(row=1, column=1, sticky='w', padx=(8, 0))
        for e in (e1, e2):
            e.bind('<Return>', self.apply_team_fields)
            e.bind('<FocusOut>', self.apply_team_fields)
        self.chips = {}
        for k, lbl in [('n', 'Players'), ('OVR', 'Team OVR'), ('G', 'GK'), ('D', 'DEF'),
                       ('M', 'MID'), ('F', 'FWD'), ('v', 'Checks')]:
            c = StatChip(f2, lbl)
            for w in (c, c.cap, c.val):
                TT.tip(w, CHIP_TIPS[k])
            c.pack(side='left', fill='x', expand=True, padx=(0, 8) if k != 'v' else 0)
            self.chips[k] = c
        self.nb = ttk.Notebook(main)
        self.nb.pack(fill='both', expand=True, pady=(10, 0))
        self.tab_squad = ttk.Frame(self.nb, style='Card.TFrame')
        self.tab_lineup = ttk.Frame(self.nb, style='Card.TFrame')
        self.tab_ratings = ttk.Frame(self.nb, style='Card.TFrame')
        self.tab_valid = ttk.Frame(self.nb, style='Card.TFrame')
        self.nb.add(self.tab_squad, text='Squad')
        self.nb.add(self.tab_lineup, text='Lineup preview')
        self.nb.add(self.tab_ratings, text='Ratings')
        self.tab_team = ttk.Frame(self.nb, style='Card.TFrame')
        self.tab_faces = ttk.Frame(self.nb, style='Card.TFrame')
        self.nb.add(self.tab_team, text='Team & set pieces')
        self.nb.add(self.tab_faces, text='Faces')
        self.tab_kits = ttk.Frame(self.nb, style='Card.TFrame')
        self.nb.add(self.tab_kits, text='Kits')
        self.nb.add(self.tab_valid, text='Validation')
        self.nb.bind('<<NotebookTabChanged>>', lambda e: self.on_tab())
        self._build_squad()
        self._build_lineup()
        self._build_ratings()
        self._build_valid()
        self._build_team_tab()
        self._build_faces()
        self.kits = kitsui.KitsTab(self, self.tab_kits, dict(
            CARD=CARD, BORDER=BORDER, TEXT=TEXT, MUTED=MUTED, SUBTLE=SUBTLE, ACCENT=ACCENT, ACCENT_L=ACCENT_L,
            WARN=WARN, ERR=ERR, OK=OK, FONT=FONT, PREVIEW_BG=PREVIEW_BG))

        foot = tk.Frame(self, bg=CARD)
        foot.pack(fill='x', side='bottom', before=self._body)
        tk.Frame(self, bg=BORDER, height=1).pack(fill='x', side='bottom', before=self._body)
        # Magical Kenya and Made in Kenya, bottom right
        self._foot_logos = []
        hi = self.winfo_fpixels('1i') > 120
        for f in ('made_in_kenya', 'magical_kenya'):
            try:
                img = tk.PhotoImage(master=self, file=os.path.join(ASSETS, f + ('@2x' if hi else '') + '.png'))
            except Exception:
                continue
            self._foot_logos.append(img)
            # the logos are made for a white background: in dark mode they sit on a light chip
            lbg = LOGO_BG if MODE == 'dark' else CARD
            lg = tk.Label(foot, image=img, bg=lbg, bd=0, padx=4 if MODE == 'dark' else 0)
            lg.pack(side='right', padx=(0, 12), pady=3)
            TT.tip(lg, 'Made in Kenya' if f == 'made_in_kenya' else 'Magical Kenya')
        ttk.Label(foot, textvariable=self.status, style='Status.TLabel', anchor='w').pack(side='left', fill='x', expand=True)

    def _placeholder(self, entry, var, text):
        def show(_e=None):
            if not var.get():
                entry.configure(foreground=SUBTLE)
                var.set(_(text))
                entry._ph = True

        def hide(_e=None):
            if getattr(entry, '_ph', False):
                entry._ph = False
                var.set('')
                entry.configure(foreground=TEXT)
        entry.bind('<FocusIn>', hide)
        entry.bind('<FocusOut>', show)
        show()

    def _filter_text(self):
        fe_text = self.filter.get()
        return '' if fe_text in ('Filter teams…', _('Filter teams…')) else fe_text.lower()

    # ------------------------------------------------------------ squad tab
    def _build_squad(self):
        t = self.tab_squad
        wrap = ttk.Frame(t, style='Card.TFrame')
        wrap.pack(fill='both', expand=True, padx=14, pady=10)
        left = ttk.Frame(wrap, style='Card.TFrame')
        cols = ('num', 'name', 'pos', 'rating', 'est', 'age', 'nat', 'face', 'pid')
        heads = {'num': '#', 'name': 'Player', 'pos': 'Pos', 'rating': 'Rating', 'est': 'Est. OVR', 'age': 'Age',
                 'nat': 'Nation', 'face': 'Face',
                 'pid': 'Player ID', 'note': 'Source'}
        widths = {'num': 40, 'name': 190, 'pos': 50, 'rating': 56, 'est': 70, 'age': 42, 'nat': 78, 'face': 60, 'pid': 88}
        fm = tkfont.Font(family=FONT, size=10)
        fh = tkfont.Font(family=FONT_SB, size=10)
        widths['face'] = max(widths['face'], max(fm.measure(_(w)) for w in ('own', 'shared', 'generic')) + 14)
        for c in cols:
            widths[c] = max(widths[c], fh.measure(_(heads[c])) + 18)
        self.tree = ttk.Treeview(left, columns=cols, show='headings', selectmode='browse')
        for c in cols:
            self.tree.heading(c, text=heads[c], command=lambda c=c: self.sort_by(c))
            self.tree.column(c, width=widths[c], anchor='w' if c in ('name', 'note') else 'center',
                             stretch=c == 'name')
        self.tree.tag_configure('odd', background=ROW_ALT)
        self.tree.tag_configure('gold', foreground=GOLD)
        self.tree.tag_configure('good', foreground=ACCENT)
        self.tree.tag_configure('low', foreground=MUTED)
        self.tree.tag_configure('sep', background=HOVER, foreground=SUBTLE)
        self.tree.bind('<Double-1>', lambda e: self.open_attributes())
        sb = ttk.Scrollbar(left, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self.tree.pack(side='left', fill='both', expand=True)
        self.tree.bind('<<TreeviewSelect>>', self.on_select)
        self.tree.bind('<Delete>', lambda e: self.remove_player())

        holder = tk.Frame(wrap, bg=CARD, width=300)
        holder.pack(side='right', fill='y', padx=(16, 0))
        left.pack(side='left', fill='both', expand=True)
        holder.pack_propagate(False)
        cv = tk.Canvas(holder, bg=CARD, highlightthickness=0, width=290)
        vs = ttk.Scrollbar(holder, orient='vertical', command=cv.yview)
        cv.configure(yscrollcommand=vs.set)
        vs.pack(side='right', fill='y')
        cv.pack(side='left', fill='both', expand=True)
        ed = ttk.Frame(cv, style='Card.TFrame')
        win = cv.create_window(0, 0, window=ed, anchor='nw')

        def _sync(_e=None):
            cv.configure(scrollregion=cv.bbox('all'))
            cv.itemconfigure(win, width=cv.winfo_width() - 6)
        ed.bind('<Configure>', _sync)
        cv.bind('<Configure>', _sync)

        def _wheel(e):
            if ed.winfo_reqheight() > cv.winfo_height():
                cv.yview_scroll(int(-e.delta / 120) or (-1 if getattr(e, 'num', 0) == 4 else 1), 'units')
        cv.bind('<Enter>', lambda e: cv.bind_all('<MouseWheel>', _wheel))
        cv.bind('<Leave>', lambda e: cv.unbind_all('<MouseWheel>'))
        ttk.Label(ed, text='PLAYER', style='Cap.TLabel').pack(anchor='w')
        self.ed_title = ttk.Label(ed, text='Select a player', style='H2.TLabel', wraplength=270)
        self.ed_title.pack(anchor='w', pady=(0, 10))
        form = ttk.Frame(ed, style='Card.TFrame')
        form.pack(fill='x')
        self.ev = {k: tk.StringVar() for k in ('name', 'shirt', 'num', 'pos', 'rating', 'age', 'height', 'weight', 'pid',
                                               'nat', 'foot', 'skin')}
        r = 0

        def lab(text, row, col=0):
            ttk.Label(form, text=text, style='Muted.TLabel').grid(row=row, column=col, sticky='w', pady=(4, 0))

        lab('Full name', r)
        ttk.Entry(form, textvariable=self.ev['name']).grid(row=r + 1, column=0, columnspan=2, sticky='ew')
        lab('Shirt name', r + 2)
        ttk.Entry(form, textvariable=self.ev['shirt']).grid(row=r + 3, column=0, columnspan=2, sticky='ew')
        lab('Shirt number', r + 4)
        lab('Position', r + 4, 1)
        ttk.Spinbox(form, from_=1, to=99, textvariable=self.ev['num'], width=8).grid(row=r + 5, column=0, sticky='ew', padx=(0, 8))
        ttk.Combobox(form, values=POS, textvariable=self.ev['pos'], state='readonly', width=8).grid(row=r + 5, column=1, sticky='ew')
        lab('Rating', r + 6)
        lab('Age', r + 6, 1)
        ttk.Spinbox(form, from_=40, to=99, textvariable=self.ev['rating'], width=8).grid(row=r + 7, column=0, sticky='ew', padx=(0, 8))
        ttk.Spinbox(form, from_=15, to=45, textvariable=self.ev['age'], width=8).grid(row=r + 7, column=1, sticky='ew')
        lab('Height (cm)', r + 8)
        lab('Weight (kg)', r + 8, 1)
        ttk.Spinbox(form, from_=150, to=210, textvariable=self.ev['height'], width=8).grid(row=r + 9, column=0, sticky='ew', padx=(0, 8))
        ttk.Spinbox(form, from_=45, to=120, textvariable=self.ev['weight'], width=8).grid(row=r + 9, column=1, sticky='ew')
        lab('Nationality', r + 10)
        self.nat_choices = i18n.Choices(F.COUNTRY_CHOICES)
        ttk.Combobox(form, values=sorted(self.nat_choices.labels), textvariable=self.ev['nat']).grid(row=r + 11, column=0, columnspan=2, sticky='ew')
        lab('Stronger foot', r + 12)
        lab('Skin tone (0-15)', r + 12, 1)
        ttk.Combobox(form, values=[_('Right'), _('Left')], textvariable=self.ev['foot'], state='readonly', width=8).grid(row=r + 13, column=0, sticky='ew', padx=(0, 8))
        ttk.Spinbox(form, from_=0, to=15, textvariable=self.ev['skin'], width=8).grid(row=r + 13, column=1, sticky='ew')
        lab('Player ID', r + 14)
        ttk.Entry(form, textvariable=self.ev['pid']).grid(row=r + 15, column=0, columnspan=2, sticky='ew')
        form.columnconfigure(0, weight=1)
        form.columnconfigure(1, weight=1)
        for child in form.winfo_children():
            if isinstance(child, (ttk.Entry, ttk.Spinbox)):
                child.bind('<Return>', lambda e: self.apply_player())
        ttk.Button(ed, text='Apply changes', style='Accent.TButton', command=self.apply_player).pack(fill='x', pady=(12, 6))
        ttk.Button(ed, text='Stats, skills & positions…', command=self.open_attributes).pack(fill='x', pady=(0, 6))
        g = ttk.Frame(ed, style='Card.TFrame')
        g.pack(fill='x')
        btns = [('Add player', self.add_player, 'TButton'), ('Duplicate', self.dup_player, 'TButton'),
                ('▲ Move up', lambda: self.move(-1), 'TButton'), ('▼ Move down', lambda: self.move(1), 'TButton'),
                ('Sort squad', self.sort_squad, 'TButton'), ('Remove', self.remove_player, 'Danger.TButton')]
        for k, (txt, cmd, sty) in enumerate(btns):
            ttk.Button(g, text=txt, command=cmd, style=sty).grid(row=k // 2, column=k % 2, sticky='ew',
                                                                  padx=(0, 4) if k % 2 == 0 else (4, 0), pady=2)
        g.columnconfigure(0, weight=1)
        g.columnconfigure(1, weight=1)
        self.ed_hint = ttk.Label(ed, text='', style='Muted.TLabel', wraplength=280)
        self.ed_hint.pack(anchor='w', pady=(8, 0))

    # ------------------------------------------------------------ lineup tab
    def _build_lineup(self):
        t = self.tab_lineup
        wrap = ttk.Frame(t, style='Card.TFrame')
        wrap.pack(fill='both', expand=True, padx=14, pady=14)
        self.pitch = tk.Canvas(wrap, bg=CARD, highlightthickness=0)
        self.pitch.pack(side='left', fill='both', expand=True)
        self.pitch.bind('<Configure>', lambda e: self.draw_pitch())
        info = ttk.Frame(wrap, style='Card.TFrame', width=300)
        info.pack(side='left', fill='y', padx=(18, 0))
        info.pack_propagate(False)
        ttk.Checkbutton(info, text='Auto-pick XI, captain & set-piece\ntakers when saving',
                        variable=self.auto_lineup, command=self._persist).pack(anchor='w', pady=(0, 10))
        ttk.Label(info, text='FORMATION & ROLES', style='Cap.TLabel').pack(anchor='w')
        self.lineup_info = tk.Text(info, bg=CARD, fg=TEXT, relief='flat', font=(FONT, 10), wrap='word',
                                   highlightthickness=0, height=20)
        self.lineup_info.pack(fill='both', expand=True, pady=(6, 0))
        self.lineup_info.tag_configure('h', foreground=MUTED, font=(FONT_SB, 9))
        self.lineup_info.tag_configure('b', font=(FONT_SB, 10))

    def lineup_order(self):
        if not self.team or not self.team.players:
            return [], []
        if self.auto_lineup.get():
            o = self.team.auto_lineup()
        else:
            o = list(self.team.u[1040 + 484:1040 + 524])
        xi = [i for i in o[:11] if i < len(self.team.players)]
        return xi, self.team.formation

    def draw_pitch(self):
        """Landscape pitch, attacking to the right."""
        c = self.pitch
        c.delete('all')
        w, h = c.winfo_width(), c.winfo_height()
        if w < 80 or h < 80:
            return
        pw = min(w - 20, int((h - 20) * 1.55))
        ph = int(pw / 1.55)
        x0, y0 = (w - pw) // 2, (h - ph) // 2
        stripes = 10
        for i in range(stripes):
            c.create_rectangle(x0 + i * pw / stripes, y0, x0 + (i + 1) * pw / stripes, y0 + ph,
                               fill=PITCH if i % 2 == 0 else PITCH_L, outline='')
        line = '#7FC4A1'
        m = 10
        c.create_rectangle(x0 + m, y0 + m, x0 + pw - m, y0 + ph - m, outline=line, width=2)
        c.create_line(x0 + pw / 2, y0 + m, x0 + pw / 2, y0 + ph - m, fill=line, width=2)
        r = ph * 0.15
        c.create_oval(x0 + pw / 2 - r, y0 + ph / 2 - r, x0 + pw / 2 + r, y0 + ph / 2 + r, outline=line, width=2)
        bw, bh = pw * 0.13, ph * 0.55
        c.create_rectangle(x0 + m, y0 + (ph - bh) / 2, x0 + m + bw, y0 + (ph + bh) / 2, outline=line, width=2)
        c.create_rectangle(x0 + pw - m - bw, y0 + (ph - bh) / 2, x0 + pw - m, y0 + (ph + bh) / 2, outline=line, width=2)
        self.lineup_info.delete('1.0', 'end')
        if not self.team or not self.team.players:
            c.create_text(w / 2, h / 2, text='No team loaded', fill='white', font=(FONT_SB, 13))
            return
        xi, form = self.lineup_order()
        pl = self.team.players
        place = F.placements(self.team)
        depth = {'GK': 0.06, 'CB': 0.22, 'LB': 0.26, 'RB': 0.26, 'DMF': 0.40, 'CMF': 0.52, 'LMF': 0.55,
                 'RMF': 0.55, 'AMF': 0.67, 'LWF': 0.83, 'RWF': 0.83, 'SS': 0.76, 'CF': 0.90}
        side = {'LB': 0.13, 'LMF': 0.13, 'LWF': 0.17, 'RB': 0.87, 'RMF': 0.87, 'RWF': 0.83}
        groups = {}
        for k, fp in enumerate(form[:len(xi)]):
            if fp not in side:
                groups.setdefault(depth.get(fp, 0.5), []).append(k)
        ys = {}
        for d, ks in groups.items():
            n = len(ks)
            for j, k in enumerate(ks):
                ys[k] = 0.5 if n == 1 else 0.33 + 0.34 * j / (n - 1)
        rr = max(12, min(18, int(ph / 22)))
        real = all(0 < px < 60 and 0 < py < 104 for _, px, py in place)
        for k, i in enumerate(xi):
            fp = form[k] if k < len(form) else pl[i].pos
            if real and k < len(place):
                x = x0 + pw * (0.05 + 0.9 * place[k][1] / 48.0)
                y = y0 + ph * (0.06 + 0.88 * place[k][2] / 104.0)
            else:
                x = x0 + pw * depth.get(fp, 0.5)
                y = y0 + ph * side.get(fp, ys.get(k, 0.5))
            p = pl[i]
            fill = '#FFFFFF' if fp != 'GK' else '#FDE68A'
            c.create_oval(x - rr + 2, y - rr + 3, x + rr + 2, y + rr + 3, fill='#14553A', outline='')
            c.create_oval(x - rr, y - rr, x + rr, y + rr, fill=fill, outline='')
            c.create_text(x, y, text=str(p.number), fill=TEXT, font=(FONT_SB, 10))
            label = p.shirt_name or p.name.split()[-1]
            c.create_text(x, y + rr + 9, text=label, fill='white', font=(FONT_SB, 8))
            c.create_text(x, y + rr + 21, text='%s · %d' % (fp, round(p.rating)), fill='#CDEBDC', font=(FONT, 8))
        T = self.lineup_info
        T.insert('end', 'Formation\n', 'h')
        T.insert('end', ' – '.join(form) + '\n\n')
        T.insert('end', 'Starting XI average\n', 'h')
        if xi:
            T.insert('end', '%.1f\n\n' % (sum(pl[i].rating for i in xi) / len(xi)), 'b')
        tk_ = list(self.team.u[1040 + 524:1040 + 534])
        if self.auto_lineup.get():
            self.team.apply_lineup()  # compute takers on a scratch basis
            tk_ = list(self.team.u[1040 + 524:1040 + 534])
        names = lambda i: pl[i].name.title() if i < len(pl) else '–'
        T.insert('end', 'Captain\n', 'h')
        T.insert('end', names(tk_[9]) + '\n\n', 'b')
        T.insert('end', 'Free kicks / corners\n', 'h')
        T.insert('end', '%s, %s\n\n' % (names(tk_[0]), names(tk_[1])))
        T.insert('end', 'Penalties\n', 'h')
        T.insert('end', names(tk_[5]) + '\n\n')
        T.insert('end', 'Bench & reserves\n', 'h')
        bench = [i for i in range(len(pl)) if i not in xi]
        T.insert('end', '%d players\n\n' % len(bench))
        T.insert('end', ('Shown as it will be saved: the XI is picked automatically from the best-rated '
                         'player for each formation slot.' if self.auto_lineup.get() else
                         'Auto-pick is off, so the lineup stored in the file is kept (stale entries are tidied on save).'),
                 'h')

    # ------------------------------------------------------------ ratings tab
    def _build_ratings(self):
        t = self.tab_ratings
        wrap = ttk.Frame(t, style='Card.TFrame')
        wrap.pack(fill='both', expand=True, padx=22, pady=18)
        ttk.Label(wrap, text='Set rating targets for this team', style='H2.TLabel').grid(row=0, column=0, columnspan=6, sticky='w')
        ttk.Label(wrap, text='Ratings are the average of the stats that matter for each player\'s position. '
                             'Targets move whole position groups; Team OVR then shifts everyone so the squad '
                             'average lands on it.', style='Muted.TLabel', wraplength=820).grid(row=1, column=0, columnspan=6, sticky='w', pady=(2, 14))
        self.rv = {k: tk.StringVar() for k in ('G', 'D', 'M', 'F', 'OVR', 'cap')}
        self.rcur = {}
        heads = [('G', 'GK'), ('D', 'DEF'), ('M', 'MID'), ('F', 'FWD'), ('OVR', 'Team OVR'), ('cap', 'Max rating')]
        for j, (k, lbl) in enumerate(heads):
            ttk.Label(wrap, text=_(lbl).upper(), style='Cap.TLabel').grid(row=2, column=j, sticky='w', padx=(0, 18))
            ttk.Spinbox(wrap, from_=40, to=99, increment=1, textvariable=self.rv[k], width=8).grid(row=3, column=j, sticky='w', padx=(0, 18), pady=(2, 2))
            self.rcur[k] = ttk.Label(wrap, text='', style='Muted.TLabel')
            self.rcur[k].grid(row=4, column=j, sticky='w')
        self.keep_spread = tk.BooleanVar(value=True)
        ttk.Radiobutton(wrap, text="Keep each player's current gap to his group average",
                        variable=self.keep_spread, value=True).grid(row=5, column=0, columnspan=4, sticky='w', pady=(18, 2))
        ttk.Radiobutton(wrap, text='Use a fresh, even spread (±4 around the group target)',
                        variable=self.keep_spread, value=False).grid(row=6, column=0, columnspan=4, sticky='w')
        ttk.Label(wrap, text='FIXED RATINGS (one per line:  NAME = rating)', style='Cap.TLabel').grid(row=7, column=0, columnspan=6, sticky='w', pady=(18, 4))
        self.fixed_txt = tk.Text(wrap, height=4, width=60, relief='flat', font=(FONT, 10), bg=ROW_ALT,
                                 highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT)
        self.fixed_txt.grid(row=8, column=0, columnspan=6, sticky='w')
        sp = self.cfg.get('special_players', {})
        self.fixed_txt.insert('1.0', '\n'.join('%s = %s' % (k, v) for k, v in sp.items()))
        bb = ttk.Frame(wrap, style='Card.TFrame')
        bb.grid(row=9, column=0, columnspan=6, sticky='w', pady=(18, 0))
        ttk.Button(bb, text='Apply targets', style='Accent.TButton', command=self.apply_targets).pack(side='left')
        ttk.Button(bb, text='Load targets from batch config', command=self.targets_from_cfg).pack(side='left', padx=8)
        self.rnote = ttk.Label(wrap, text='', style='Muted.TLabel', wraplength=820)
        self.rnote.grid(row=10, column=0, columnspan=6, sticky='w', pady=(12, 0))

    def parse_fixed(self):
        out = {}
        for ln in self.fixed_txt.get('1.0', 'end').splitlines():
            if '=' in ln:
                k, v = ln.rsplit('=', 1)
                try:
                    out[k.strip().upper()] = float(v)
                except ValueError:
                    pass
        return out

    def cfg_team(self):
        if not self.team or not self.team.path:
            return None
        folder = os.path.basename(os.path.dirname(self.team.path))
        fn = os.path.basename(self.team.path).lower()
        for t in self.cfg.get('teams', []):
            if t['folder'] == folder or batch.team_filename(t['folder'], self.cfg.get('suffix', '')) == fn:
                return t
        return None

    def targets_from_cfg(self):
        t = self.cfg_team()
        if not t:
            self.toast('This team is not in the batch config.', WARN)
            return
        for k, ck in (('G', 'gk'), ('D', 'def'), ('M', 'mid'), ('F', 'fwd'), ('OVR', 'ovr')):
            self.rv[k].set(str(t.get(ck) or ''))
        self.rv['cap'].set(str(self.cfg.get('league_cap') or ''))
        self.toast('Loaded targets for %s from the batch config.' % t['folder'])

    def apply_targets(self):
        if not self.team:
            return
        def num(k):
            try:
                return float(self.rv[k].get())
            except ValueError:
                return None
        targets = {g: num(g) for g in 'GDMF'}
        fixed_names = self.parse_fixed()
        fixed = {i: fixed_names[p.name.upper().strip()] for i, p in enumerate(self.team.players)
                 if p.name.upper().strip() in fixed_names}
        batch.retarget(self.team, targets, num('OVR'), num('cap'), fixed, self.keep_spread.get())
        self.team.dirty = True
        a = self.team.averages()
        self.rnote.config(text='Applied. Now: OVR %.1f · GK %.1f · DEF %.1f · MID %.1f · FWD %.1f. Small gaps are normal '
                               'because stats are whole numbers and capped at 40-99.' % (a['OVR'], a['G'], a['D'], a['M'], a['F']))
        self.render_team()
        self.toast('Ratings updated. Save to write the file.')

    # ------------------------------------------------------------ validation tab
    def _build_valid(self):
        t = self.tab_valid
        wrap = ttk.Frame(t, style='Card.TFrame')
        wrap.pack(fill='both', expand=True, padx=22, pady=18)
        top = ttk.Frame(wrap, style='Card.TFrame')
        top.pack(fill='x')
        ttk.Label(top, text='Checks', style='H2.TLabel').pack(side='left')
        self.cross_ids = tk.BooleanVar(value=True)
        ttk.Button(top, text='Run checks', style='Accent.TButton', command=lambda: self.run_validation(True)).pack(side='right')
        ttk.Checkbutton(top, text='Also check player IDs against the other teams in the season folder',
                        variable=self.cross_ids).pack(side='right', padx=12)
        self.vlist = tk.Text(wrap, bg=CARD, relief='flat', font=(FONT, 10), highlightthickness=0, wrap='word')
        self.vlist.pack(fill='both', expand=True, pady=(12, 0))
        self.vlist.tag_configure('error', foreground=ERR)
        self.vlist.tag_configure('warn', foreground=WARN)
        self.vlist.tag_configure('ok', foreground=OK)
        self.vlist.tag_configure('m', foreground=TEXT, lmargin1=0, lmargin2=22, spacing1=4, spacing3=4)

    def season_ids(self, refresh=False):
        if self.season_dir and (refresh or self._season_ids is None):
            self._season_ids = scan_ids(self.season_dir)
        return self._season_ids or {}

    def run_validation(self, refresh=False):
        if not self.team:
            return []
        sids = self.season_ids(refresh) if (self.cross_ids.get() and self.season_dir) else None
        issues = validate(self.team, sids)
        kw = self.kit_warnings()
        if kw:
            issues = [i for i in issues if i[0] != 'ok'] + kw
        self.vlist.config(state='normal')
        self.vlist.delete('1.0', 'end')
        icon = {'error': '●  ', 'warn': '▲  ', 'ok': '✓  '}
        for lvl, msg in issues:
            self.vlist.insert('end', icon[lvl], lvl)
            self.vlist.insert('end', msg + '\n', 'm')
        self.vlist.config(state='disabled')
        errs = sum(1 for l, _ in issues if l == 'error')
        warns = sum(1 for l, _ in issues if l == 'warn')
        if errs:
            self.chips['v'].set('%d error%s' % (errs, 's' if errs > 1 else ''), ERR)
        elif warns:
            self.chips['v'].set('%d warning%s' % (warns, 's' if warns > 1 else ''), WARN)
        else:
            self.chips['v'].set('All good', OK)
        return issues

    def kit_warnings(self):
        t = self.team
        if not t or not t.path:
            return []
        from . import kits as K
        d = os.path.dirname(t.path)
        out = []
        en = K.emblem_name(t)
        if en and not K.find_image(d, en):
            out.append(('warn', 'Badge: %s is not in the team folder (Team & set pieces → Change badge / Use this file)' % en))
        for k in K.kits(t):
            if k.used and k.image and not K.find_image(d, k.image):
                out.append(('warn', 'Kit %s: %s is not in the team folder (Kits tab → Import PNG)' % (k.short_code, k.image)))
        return out

    # ------------------------------------------------------------ season / files
    def choose_season(self):
        d = filedialog.askdirectory(title='Choose a season folder (contains one folder per team)',
                                    initialdir=self.season_dir or ROOT_DIR)
        if d:
            self.open_season(d)

    def open_season(self, d):
        files = []
        for root, dirs, fs in os.walk(d):
            if os.path.relpath(root, d).count(os.sep) > 1:
                continue
            for f in fs:
                if f.lower().endswith('.ted'):
                    files.append(os.path.join(root, f))
        files.sort(key=lambda p: os.path.basename(os.path.dirname(p)).lower())
        self.season_dir = os.path.normpath(d)
        self.season_files = files
        self._season_ids = None
        self.season_lbl.config(text=os.path.basename(self.season_dir))
        self.settings['season_dir'] = self.season_dir
        self._persist()
        self.fill_sidebar()
        self.toast('Opened %s · %d team files' % (os.path.basename(d), len(files)))

    def fill_sidebar(self):
        if not hasattr(self, 'side_tree'):
            return
        tr = self.side_tree
        tr.delete(*tr.get_children())
        q = self._filter_text()
        n = 0
        for p in self.season_files:
            folder = os.path.basename(os.path.dirname(p))
            if q and q not in folder.lower() and q not in os.path.basename(p).lower():
                continue
            label = '  %s\n  %s' % (folder, os.path.basename(p))
            tr.insert('', 'end', iid=p, text=label)
            n += 1
        self.side_count.config(text='%d team file%s' % (n, '' if n == 1 else 's'))
        if self.team and self.team.path in self.season_files and tr.exists(self.team.path):
            tr.selection_set(self.team.path)

    def on_side_select(self, _e=None):
        sel = self.side_tree.selection()
        if not sel or (self.team and sel[0] == self.team.path):
            return
        if not self.confirm_discard():
            if self.team and self.side_tree.exists(self.team.path):
                self.side_tree.selection_set(self.team.path)
            return
        self.load(sel[0])

    def open_ted(self):
        if not self.confirm_discard():
            return
        p = filedialog.askopenfilename(title='Open team file', filetypes=[('PES 2021 team file', '*.ted'), ('All files', '*.*')],
                                       initialdir=self.season_dir or ROOT_DIR)
        if p:
            self.load(p)

    def load(self, path):
        try:
            self.team = Ted.load(path)
        except Exception as e:
            messagebox.showerror('Could not open', str(e))
            return
        self.sel_index = None
        self.render_team()
        self.targets_reset()
        self.toast('Loaded %s' % os.path.basename(path))

    def targets_reset(self):
        if not self.team:
            return
        a = self.team.averages()
        for g in 'GDMF':
            self.rv[g].set('%.0f' % a[g] if a[g] else '')
        self.rv['OVR'].set('%.0f' % a['OVR'])
        self.rv['cap'].set(str(self.cfg.get('league_cap') or 99))

    def confirm_discard(self):
        if self.team and self.team.dirty:
            r = messagebox.askyesnocancel('Unsaved changes', 'Save changes to %s first?' % (self.team.name or 'this team'))
            if r is None:
                return False
            if r:
                return self.save()
        return True

    def revert(self):
        if self.team and self.team.path and os.path.exists(self.team.path):
            if self.team.dirty and not messagebox.askyesno('Revert', 'Discard all unsaved changes?'):
                return
            self.load(self.team.path)

    def save(self):
        if not self.team:
            return False
        if not self.team.path:
            return self.save_as()
        return self._write(self.team.path)

    def save_as(self):
        if not self.team:
            return False
        p = filedialog.asksaveasfilename(title='Save team file as', defaultextension='.ted',
                                         filetypes=[('PES 2021 team file', '*.ted')],
                                         initialdir=os.path.dirname(self.team.path) if self.team.path else ROOT_DIR,
                                         initialfile=os.path.basename(self.team.path) if self.team.path else 'team.ted')
        if not p:
            return False
        ok = self._write(p)
        if ok and self.season_dir and os.path.normcase(p).startswith(os.path.normcase(self.season_dir)):
            self.open_season(self.season_dir)
        return ok

    def _write(self, path):
        self.apply_team_fields()
        issues = self.run_validation(refresh=True)
        errs = [m for l, m in issues if l == 'error']
        if errs:
            if not messagebox.askyesno('Problems found', 'There %s %d problem%s:\n\n• %s\n\nSave anyway?' % (
                    'is' if len(errs) == 1 else 'are', len(errs), '' if len(errs) == 1 else 's', '\n• '.join(errs[:8]))):
                self.nb.select(self.tab_valid)
                return False
        try:
            if os.path.exists(path) and not os.path.exists(path + '.bak'):
                with open(path, 'rb') as src, open(path + '.bak', 'wb') as dst:
                    dst.write(src.read())
            self.team.save(path, auto_lineup=self.auto_lineup.get())
        except Exception as e:
            messagebox.showerror('Save failed', str(e))
            return False
        self._season_ids = None
        self.render_team()
        self.toast('Saved %s' % os.path.basename(path), OK)
        return True

    # ------------------------------------------------------------ rendering
    def render_team(self):
        t = self.team
        dirty = ' •' if t and t.dirty else ''
        self.title('TED Studio' + (' — %s%s' % (t.name, dirty) if t else ''))
        if not t:
            self.badge_lbl.config(image='', width=0)
            for c in self.chips.values():
                c.set('–', TEXT)
            self.tree.delete(*self.tree.get_children())
            self.draw_pitch()
            self.kits.render()
            return
        self.team_title.config(text=(t.name or '(unnamed team)') + dirty)
        self.render_badge()
        meta = 'Team ID %d   ·   %s   ·   Coach %s   ·   %s' % (
            t.team_id, t.stadium.title() or 'no stadium', t.coach_name or '–',
            os.path.basename(t.path) if t.path else 'unsaved')
        self.team_meta.config(text=meta)
        self.v_tname.set(t.name)
        self.v_tshort.set(t.short)
        a = t.averages()
        n = len(t.players)
        self.chips['n'].set('%d / %d' % (n, MAX_PLAYERS), ERR if n > MAX_PLAYERS else TEXT)
        self.chips['OVR'].set('%.1f' % a['OVR'], ACCENT)
        for g in 'GDMF':
            self.chips[g].set('%.1f' % a[g] if a[g] else '–', TEXT)
        for k in self.rcur:
            if k in a:
                self.rcur[k].config(text='now %.1f' % a[k])
        self.fill_tree()
        self.render_team_tab()
        self.render_faces()
        self.kits.render()
        self.run_validation()
        if self.nb.index('current') == 1:
            self.draw_pitch()

    def fill_tree(self):
        tr = self.tree
        tr.delete(*tr.get_children())
        faces = F.face_status(self.team.players)
        for i, p in enumerate(self.team.players):
            r = p.rating
            tags = ['odd'] if i % 2 else []
            tags.append('gold' if r >= 72 else 'good' if r >= 68 else 'low' if r < 58 else '')
            tr.insert('', 'end', iid=str(i), values=(p.number, p.name, p.pos, '%.0f' % r, '%.0f' % F.est_overall(p),
                                                    p.age, F.country_label(p.nationality)[:12], faces[i],
                                                    p.pid), tags=[x for x in tags if x])
        if self.sel_index is not None and self.sel_index < len(self.team.players):
            tr.selection_set(str(self.sel_index))
            tr.see(str(self.sel_index))

    def on_tab(self):
        if self.nb.index('current') == 1:
            self.draw_pitch()
        elif self.nb.select() == str(self.tab_kits):
            self.kits.redraw()

    def on_select(self, _e=None):
        sel = self.tree.selection()
        if not sel or not self.team:
            return
        self.sel_index = int(sel[0])
        p = self.team.players[self.sel_index]
        self.ed_title.config(text=p.name.title() or '(no name)')
        vals = dict(name=p.name, shirt=p.shirt_name, num=p.number, pos=p.pos, rating='%.0f' % p.rating,
                    age=p.age, height=p.height, weight=p.weight, pid=p.pid, nat=_(F.country_label(p.nationality)),
                    foot=_('Left') if F.get(p, 'strongerFoot') else _('Right'), skin=F.get(p, 'skin'))
        for k, v in vals.items():
            self.ev[k].set(str(v))
        self.ed_hint.config(text='Slot %d · estimated game OVR %.0f · %s' % (
            self.sel_index + 1, F.est_overall(p), p.note or 'from file'))

    def apply_team_fields(self, _e=None):
        if not self.team:
            return
        n, s = self.v_tname.get().strip(), self.v_tshort.get().strip().upper()[:3]
        if n and n != self.team.name:
            self.team.name = n
            self.team.dirty = True
        if s and s != self.team.short:
            self.team.short = s
            self.team.dirty = True
        if self.team.dirty:
            self.title('TED Studio — %s •' % self.team.name)
            self.team_title.config(text=self.team.name + ' •')

    def apply_player(self):
        if not self.team or self.sel_index is None:
            return
        p = self.team.players[self.sel_index]
        try:
            num = int(self.ev['num'].get())
            pid = int(self.ev['pid'].get())
            rating = float(self.ev['rating'].get())
            age, ht, wt = int(self.ev['age'].get()), int(self.ev['height'].get()), int(self.ev['weight'].get())
            skin = int(self.ev['skin'].get())
        except ValueError:
            messagebox.showwarning('Check the values', 'Number, rating, age, height, weight and ID must be whole numbers.')
            return
        name = self.ev['name'].get().strip().upper()
        shirt = self.ev['shirt'].get().strip().upper() or (name.split()[-1] if name else '')
        if name != p.name:
            p.name = name
        if shirt != p.shirt_name:
            p.shirt_name = shirt
        if self.ev['pos'].get() != p.pos:
            p.set_pos(self.ev['pos'].get(), clear=True)
        if round(rating) != round(p.rating):
            p.set_rating(max(40, min(99, rating)))
        p.number = max(0, min(99, num))
        if pid != p.pid:
            p.pid = pid
        p.age, p.height, p.weight = age, ht, wt
        cid = F.country_id(self.nat_choices.value(self.ev['nat'].get()))
        if cid:
            F.put(p, 'country', cid)
        F.put(p, 'strongerFoot', 1 if self.ev['foot'].get() in ('Left', _('Left')) else 0)
        if skin != F.get(p, 'skin'):
            F.put(p, 'skin', max(0, min(15, skin)))
        self.team.dirty = True
        self.render_team()
        self.on_select()
        self.toast('Updated %s' % p.name.title())

    def free_number(self):
        used = {p.number for p in self.team.players}
        return next((k for k in range(1, 100) if k not in used), 0)

    def new_id(self):
        taken = set(self.season_ids(True).keys()) | {p.pid for p in self.team.players}
        ref = rpath(self.cfg.get('reference_folder'))
        n = max([FIRST_NEW_ID - 1] + [i for i in taken if i >= 0x80000000]) + 1
        if ref and os.path.isdir(ref):
            n = max(n, max([FIRST_NEW_ID - 1] + [i for i in scan_ids(ref) if i >= 0x80000000]) + 1)
        while n in taken:
            n += 1
        return n

    def add_player(self):
        if not self.team:
            return
        if len(self.team.players) >= MAX_PLAYERS:
            messagebox.showinfo('Squad full', 'A team can hold at most %d players.' % MAX_PLAYERS)
            return
        pos = 'CMF'
        if self.sel_index is not None:
            pos = self.team.players[self.sel_index].pos
        tpl = self.team.template_for(POSG[pos])
        if not tpl:
            messagebox.showinfo('No template', 'Load a team that has at least one player to use as a template.')
            return
        p = tpl.copy()
        p.pid = self.new_id()
        p.name = 'NEW PLAYER'
        p.shirt_name = 'PLAYER'
        p.set_pos(pos, clear=True)
        p.number = self.free_number()
        p.extra = 0
        p.note = 'new ID %d' % p.pid
        self.team.players.append(p)
        self.team.dirty = True
        self.sel_index = len(self.team.players) - 1
        self.render_team()
        self.on_select()
        self.toast('Added a player with new ID %d. Edit the details on the right.' % p.pid)

    def dup_player(self):
        if not self.team or self.sel_index is None:
            return
        if len(self.team.players) >= MAX_PLAYERS:
            messagebox.showinfo('Squad full', 'A team can hold at most %d players.' % MAX_PLAYERS)
            return
        p = self.team.players[self.sel_index].copy()
        p.pid = self.new_id()
        p.number = self.free_number()
        p.note = 'copy, new ID %d' % p.pid
        self.team.players.insert(self.sel_index + 1, p)
        self.team.dirty = True
        self.sel_index += 1
        self.render_team()
        self.on_select()

    def remove_player(self):
        if not self.team or self.sel_index is None:
            return
        p = self.team.players[self.sel_index]
        if not messagebox.askyesno('Remove player', 'Remove %s from the squad?' % p.name.title()):
            return
        del self.team.players[self.sel_index]
        self.team.dirty = True
        self.sel_index = min(self.sel_index, len(self.team.players) - 1) if self.team.players else None
        self.render_team()
        if self.sel_index is not None:
            self.on_select()

    def move(self, d):
        if not self.team or self.sel_index is None:
            return
        i, j = self.sel_index, self.sel_index + d
        if 0 <= j < len(self.team.players):
            pl = self.team.players
            pl[i], pl[j] = pl[j], pl[i]
            self.sel_index = j
            self.team.dirty = True
            self.render_team()

    def sort_squad(self):
        if not self.team:
            return
        self.team.players.sort(key=lambda p: (POS.index(p.pos) if p.pos != 'GK' else -1, -p.rating))
        self.team.players.sort(key=lambda p: 'GDMF'.index(p.group))
        self.team.dirty = True
        self.sel_index = None
        self.render_team()

    def sort_by(self, col):
        if not self.team:
            return
        keyf = {'num': lambda p: p.number, 'name': lambda p: p.name, 'pos': lambda p: POS.index(p.pos),
                'rating': lambda p: -p.rating, 'est': lambda p: -F.est_overall(p), 'age': lambda p: p.age,
                'nat': lambda p: F.country_label(p.nationality), 'face': lambda p: 0,
                'pid': lambda p: p.pid}[col]
        self.team.players.sort(key=keyf)
        self.team.dirty = True
        self.sel_index = None
        self.render_team()

    def export_csv(self):
        if not self.team:
            return
        p = filedialog.asksaveasfilename(title='Export squad', defaultextension='.csv', filetypes=[('CSV', '*.csv')],
                                         initialfile=(self.team.name or 'team').replace(' ', '_') + '.csv')
        if not p:
            return
        with open(p, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['Team Name', 'Slot', 'Player ID', 'Player Name', 'Shirt Name', 'Position', 'Jersey',
                        'Rating', 'Age', 'Height', 'Weight'])
            for i, pl in enumerate(self.team.players):
                w.writerow([self.team.name, i + 1, pl.pid, pl.name, pl.shirt_name, pl.pos, pl.number,
                            round(pl.rating, 1), pl.age, pl.height, pl.weight])
        self.toast('Exported %s' % os.path.basename(p), OK)

    # ------------------------------------------------------------ team & set pieces tab
    def _build_team_tab(self):
        t = self.tab_team
        wrap = ttk.Frame(t, style='Card.TFrame')
        wrap.pack(fill='both', expand=True, padx=22, pady=16)
        ttk.Label(wrap, text='Club details', style='H2.TLabel').grid(row=0, column=0, columnspan=4, sticky='w')
        self.v_stadium, self.v_coach = tk.StringVar(), tk.StringVar()
        ttk.Label(wrap, text='Stadium name', style='Muted.TLabel').grid(row=1, column=0, sticky='w', pady=(8, 0))
        ttk.Entry(wrap, textvariable=self.v_stadium, width=30).grid(row=2, column=0, sticky='w')
        ttk.Label(wrap, text='Coach name', style='Muted.TLabel').grid(row=1, column=1, sticky='w', pady=(8, 0), padx=(18, 0))
        ttk.Entry(wrap, textvariable=self.v_coach, width=24).grid(row=2, column=1, sticky='w', padx=(18, 0))
        ttk.Button(wrap, text='Apply', command=self.apply_club).grid(row=2, column=2, sticky='w', padx=(12, 0))
        bf = ttk.Frame(t, style='Card.TFrame', width=290)
        bf.pack(side='right', fill='y', padx=(0, 22), pady=16, before=wrap)
        bf.pack_propagate(False)
        ttk.Label(bf, text='TEAM BADGE', style='Cap.TLabel').pack(anchor='w')
        bh = tk.Frame(bf, bg=BORDER)
        bh.pack(anchor='w', pady=(4, 6))
        self.badge_big = tk.Label(bh, bg=PREVIEW_BG, width=150, height=150, bd=0)
        self.badge_big.pack(padx=1, pady=1)
        self._badge_big_img = None
        self.badge_info = ttk.Label(bf, text='', style='Muted.TLabel', wraplength=280, justify='left')
        self.badge_info.pack(anchor='w')
        bb2 = ttk.Frame(bf, style='Card.TFrame')
        bb2.pack(anchor='w', pady=(6, 0))
        ttk.Button(bb2, text='Change badge…', command=self.change_badge).pack(side='left')
        self.badge_use = ttk.Button(bb2, text='Use this file', command=self.use_found_badge)
        self.badge_use.pack(side='left', padx=6)
        ttk.Label(wrap, text='Captain & set-piece takers', style='H2.TLabel').grid(row=3, column=0, columnspan=4, sticky='w', pady=(22, 0))
        ttk.Label(wrap, text='Used when "Auto-pick XI, captain & set-piece takers" (Lineup preview tab) is off; '
                             'otherwise they are chosen automatically on save.',
                  style='Muted.TLabel', wraplength=760).grid(row=4, column=0, columnspan=4, sticky='w')
        self.taker_vars, self.taker_cbs = {}, {}
        for j, (lbl, idx) in enumerate(F.TAKERS):
            r, c = 5 + (j // 2) * 2, (j % 2)
            ttk.Label(wrap, text=lbl, style='Muted.TLabel').grid(row=r, column=c, sticky='w', pady=(8, 0), padx=(18 if c else 0, 0))
            v = tk.StringVar()
            cb = ttk.Combobox(wrap, textvariable=v, state='readonly', width=30)
            cb.grid(row=r + 1, column=c, sticky='w', padx=(18 if c else 0, 0))
            cb.bind('<<ComboboxSelected>>', lambda e, idx=idx, v=v: self.set_taker(idx, v))
            self.taker_vars[idx], self.taker_cbs[idx] = v, cb

    def render_badge(self):
        from . import kits as K
        t = self.team
        d = os.path.dirname(t.path) if t and t.path else None
        path, exact = K.find_badge(t, d) if t else (None, False)
        self._badge_path, self._badge_exact = path, exact
        key = (path, os.path.getmtime(path)) if path else None
        if key != getattr(self, '_badge_key', None):
            self._badge_key = key
            self._badge_img = self._badge_big_img = None
            if path:
                try:
                    self._badge_img = K.badge_photo(self, path, 52)
                    self._badge_big_img = K.badge_photo(self, path, 150)
                except Exception:
                    self._badge_path = path = None
        self.badge_lbl.config(image=self._badge_img or '', width=52 if self._badge_img else 0, height=52)
        self.badge_big.config(image=self._badge_big_img or '', text='' if self._badge_big_img else 'No badge',
                              fg=SUBTLE, font=(FONT, 10), width=150 if self._badge_big_img else 18,
                              height=150 if self._badge_big_img else 9)
        name = K.emblem_name(t) if t else ''
        if path and exact:
            info = 'Emblem file: %s' % name
        elif path:
            info = 'The .ted names "%s", which is not in the team folder. Showing %s instead.' % (
                name or '(none)', os.path.basename(path))
        else:
            info = 'The .ted names "%s"; no badge PNG found in the team folder.' % (name or '(none)')
        self.badge_info.config(text=info)
        self.badge_use.state(['!disabled'] if path and not exact else ['disabled'])

    def use_found_badge(self):
        from . import kits as K
        if self.team and self._badge_path and not self._badge_exact:
            K.set_emblem_name(self.team, os.path.basename(self._badge_path))
            self.team.dirty = True
            self.render_team()
            self.toast('The team now names %s as its emblem. Save to write the file.' % os.path.basename(self._badge_path))

    def change_badge(self):
        from . import kits as K
        t = self.team
        if not t:
            return
        if not t.path:
            messagebox.showinfo('Save the team first', 'Save this team as a .ted first, so the badge has a folder to go in.')
            return
        f = filedialog.askopenfilename(title='Badge / logo PNG',
                                       filetypes=[('Picture (PNG, DDS, FTEX)', K.TEXTURE_TYPES), ('All files', '*.*')],
                                       initialdir=self.settings.get('badge_dir') or os.path.dirname(t.path))
        if not f:
            return
        self.settings['badge_dir'] = os.path.dirname(f)
        d = os.path.dirname(t.path)
        is_png = f.lower().endswith('.png')
        name = os.path.basename(f) if (is_png and os.path.normcase(os.path.dirname(f)) == os.path.normcase(d)) else \
            '%s.png' % os.path.basename(d)
        if len(name.encode('utf8')) >= K.EMBLEM_LEN:
            name = 'emblem.png'
        dst = os.path.join(d, name)
        try:
            if not is_png:
                K.to_png(f, dst)
            elif os.path.normcase(os.path.abspath(f)) != os.path.normcase(os.path.abspath(dst)):
                import shutil
                shutil.copyfile(f, dst)
        except Exception as e:
            messagebox.showerror('Could not copy', str(e))
            return
        K.set_emblem_name(t, name)
        t.dirty = True
        self.render_team()
        self.toast('Badge set to %s (copied into the team folder). Save to write the .ted.' % name)

    def render_team_tab(self):
        t = self.team
        if not t:
            return
        self.v_stadium.set(F.stadium(t))
        self.v_coach.set(t.coach_name)
        names = ['%d  %s' % (p.number, p.name.title()) for p in t.players]
        tk_ = F.takers(t)
        for idx, cb in self.taker_cbs.items():
            cb['values'] = names
            i = tk_[idx]
            self.taker_vars[idx].set(names[i] if i < len(names) else '')

    def apply_club(self):
        if not self.team:
            return
        F.set_stadium(self.team, self.v_stadium.get().strip().upper())
        F.set_coach(self.team, self.v_coach.get().strip().upper())
        self.team.dirty = True
        self.render_team()
        self.toast('Club details updated. Save to write the file.')

    def set_taker(self, idx, var):
        names = list(self.taker_cbs[idx]['values'])
        if var.get() in names:
            F.set_taker(self.team, idx, names.index(var.get()))
            self.team.dirty = True
            if self.auto_lineup.get():
                self.toast('Note: auto-pick is on, so takers will be re-chosen on save. Turn it off in Lineup preview to keep yours.', WARN)
            else:
                self.toast('Set-piece taker updated.')

    # ------------------------------------------------------------ faces tab
    def _build_faces(self):
        t = self.tab_faces
        wrap = ttk.Frame(t, style='Card.TFrame')
        wrap.pack(fill='both', expand=True, padx=22, pady=16)
        ttk.Label(wrap, text='Player faces', style='H2.TLabel').pack(anchor='w')
        ttk.Label(wrap, text='Each player carries a face block (face, hair, body, skin). Players copied from a template '
                             'all share one face, so they look like twins in the game. This gives each of them a real, '
                             'unused face taken from the reference season (and any extra .ted folder you add). '
                             'A player whose name matches a donor gets that exact face.',
                  style='Muted.TLabel', wraplength=860).pack(anchor='w', pady=(2, 10))
        self.face_summary = ttk.Label(wrap, text='', style='Card.TLabel', font=(FONT_SB, 11))
        self.face_summary.pack(anchor='w')
        src = ttk.Frame(wrap, style='Card.TFrame')
        src.pack(fill='x', pady=(12, 0))
        ttk.Label(src, text='Extra donor folder (optional)', style='Muted.TLabel').pack(side='left')
        self.v_donor = tk.StringVar(value=self.settings.get('donor_dir', ''))
        ttk.Entry(src, textvariable=self.v_donor, width=60).pack(side='left', padx=8)
        ttk.Button(src, text='Browse…', command=self.pick_donor).pack(side='left')
        self.face_avoid = tk.BooleanVar(value=True)
        ttk.Checkbutton(wrap, text="Don't reuse faces already used by other teams in the season folder",
                        variable=self.face_avoid).pack(anchor='w', pady=(12, 0))
        bb = ttk.Frame(wrap, style='Card.TFrame')
        bb.pack(anchor='w', pady=(14, 0))
        ttk.Button(bb, text='Give faces to players without their own', style='Accent.TButton',
                   command=lambda: self.do_faces(True)).pack(side='left')
        ttk.Button(bb, text='New faces for the whole squad', command=lambda: self.do_faces(False)).pack(side='left', padx=8)
        ttk.Label(wrap, text='Face column in Squad: own = unique face · shared = same face as 2+ team-mates · '
                             'generic = blank game body.', style='Muted.TLabel').pack(anchor='w', pady=(14, 0))

    def render_faces(self):
        if not self.team:
            return
        st = F.face_status(self.team.players)
        self.face_summary.config(text='%d own  ·  %d shared  ·  %d generic' % (
            st.count('own'), st.count('shared'), st.count('generic')))

    def pick_donor(self):
        d = filedialog.askdirectory(title='Folder with .ted files to take faces from', initialdir=ROOT_DIR)
        if d:
            self.v_donor.set(d)
            self.settings['donor_dir'] = d
            save_settings(self.settings)

    def do_faces(self, only_missing):
        if not self.team:
            return
        self.config(cursor='watch')
        self.update()
        teds = []
        for d in (rpath(self.cfg.get('reference_folder')), self.v_donor.get().strip()):
            if d and os.path.isdir(d):
                for root, _d, fs in os.walk(d):
                    for f in fs:
                        if f.lower().endswith('.ted'):
                            try:
                                teds.append(Ted.load(os.path.join(root, f)))
                            except Exception:
                                pass
        donors = F.donors_from(teds)
        avoid = set()
        if self.face_avoid.get() and self.season_dir:
            me = os.path.normcase(self.team.path or '')
            for p in self.season_files:
                if os.path.normcase(p) != me:
                    try:
                        avoid |= {F.face_blob(x) for x in Ted.load(p).players}
                    except Exception:
                        pass
        self.config(cursor='')
        if not donors:
            messagebox.showinfo('No faces found', 'Set a reference season in the batch settings or pick a donor folder with .ted files.')
            return
        n = F.give_faces(self.team.players, donors, only_missing=only_missing, avoid=avoid)
        if not n:
            self.toast('Every player already has his own face.')
            return
        self.team.dirty = True
        self.render_team()
        self.toast('Gave %d players a face (from %d donor faces). Save to write the file.' % (n, len(donors)))

    # ------------------------------------------------------------ attributes
    def open_attributes(self):
        if not self.team or self.sel_index is None:
            return
        AttributesDialog(self, self.team.players[self.sel_index])

    # ------------------------------------------------------------ tools
    def paste_squad(self):
        if not self.team:
            messagebox.showinfo('Open a team first', 'Open the team you want to fill, then paste its squad.')
            return
        d = ImportDialog(self)
        d.paste()

    def export_json(self):
        if not self.team:
            return
        p = filedialog.asksaveasfilename(title='Export team as JSON', defaultextension='.json',
                                         filetypes=[('JSON', '*.json')],
                                         initialfile=(self.team.name or 'team').replace(' ', '_') + '.json')
        if not p:
            return
        t = self.team
        data = dict(team_id=t.team_id, name=t.name, short=t.short, stadium=F.stadium(t), coach=t.coach_name,
                    formation=[dict(pos=a, x=b, y=c) for a, b, c in F.placements(t)],
                    takers={lbl: F.takers(t)[idx] for lbl, idx in F.TAKERS}, players=[])
        for i, pl in enumerate(t.players):
            data['players'].append(dict(
                slot=i + 1, id=pl.pid, name=pl.name, shirt_name=pl.shirt_name, number=pl.number, position=pl.pos,
                rating=round(pl.rating, 1), est_game_ovr=round(F.est_overall(pl)), age=pl.age, height=pl.height,
                weight=pl.weight, nationality=F.country_label(pl.nationality),
                foot='Left' if F.get(pl, 'strongerFoot') else 'Right',
                playing_style=F.PLAYING_STYLES[min(F.get(pl, 'playingStyle'), len(F.PLAYING_STYLES) - 1)],
                stats={k: pl.stat(k) for k, _ in F.STAT_LABELS},
                positions={ps: F.PROF[F.pos_rating(pl, ps)] for ps in POS},
                skills=[n for n, b, bit in F.SKILLS if F.get_flag(pl, b, bit)],
                com_styles=[n for n, b, bit in F.COM_STYLES if F.get_flag(pl, b, bit)],
                form=F.get(pl, 'form'), injury_resistance=F.get(pl, 'injuryResistance'),
                weak_foot_usage=F.get(pl, 'weakFootUsage'), weak_foot_accuracy=F.get(pl, 'weakFootAccuracy'),
                reputation=F.get(pl, 'reputation'), skin=F.get(pl, 'skin')))
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        self.toast('Exported %s' % os.path.basename(p), OK)

    def crypt(self, encrypt):
        src = filedialog.askopenfilename(title='Choose a %s .ted' % ('decrypted' if encrypt else 'game'),
                                         filetypes=[('Team file', '*.ted *.bin'), ('All files', '*.*')],
                                         initialdir=self.season_dir or ROOT_DIR)
        if not src:
            return
        with open(src, 'rb') as f:
            b = f.read()
        if len(b) != TED_SIZE:
            messagebox.showerror('Wrong size', 'Expected a PES 2021 team file of %d bytes.' % TED_SIZE)
            return
        base, ext = os.path.splitext(src)
        dst = filedialog.asksaveasfilename(title='Save as', initialfile=os.path.basename(
            base + ('_encrypted.ted' if encrypt else '_decrypted.ted')), initialdir=os.path.dirname(src))
        if not dst:
            return
        out = mask(b) if encrypt else unmask(b)
        with open(dst, 'wb') as f:
            f.write(out)
        self.toast('%s %s' % ('Encrypted' if encrypt else 'Decrypted', os.path.basename(dst)), OK)

    # ------------------------------------------------------------ import roster
    def season_nationalities(self):
        if not self.season_dir or not self.season_files:
            messagebox.showinfo('Open a season', 'Open a season folder first.')
            return
        f = filedialog.askopenfilename(title='Roster with a Nationality column', initialdir=ROOT_DIR,
                                       filetypes=[('Roster', '*.csv *.xlsx *.xlsm'), ('All files', '*.*')])
        if not f:
            return
        try:
            rows = read_roster(f)
        except Exception as e:
            messagebox.showerror('Could not read roster', str(e))
            return
        if not any(r.get('nat') for r in rows):
            messagebox.showinfo('No nationalities', 'That file has no Nationality (or Country) column.')
            return
        self.config(cursor='watch')
        self.update()
        me = os.path.normcase(self.team.path) if self.team and self.team.path else None
        lines, total, unk_all = [], 0, set()
        for path in self.season_files:
            try:
                open_one = me and os.path.normcase(path) == me
                t = self.team if open_one else Ted.load(path)
                tr = batch.team_rows(rows, t, os.path.basename(os.path.dirname(path)), self.cfg)
                if not tr:
                    lines.append('%s: not in the file' % (t.name or os.path.basename(path)))
                    continue
                ch, m, unk, um = batch.update_nationalities(t, tr)
                unk_all |= set(unk)
                total += ch
                if ch and open_one:
                    t.dirty = True
                elif ch:
                    if not os.path.exists(path + '.bak'):
                        with open(path, 'rb') as a, open(path + '.bak', 'wb') as b:
                            b.write(a.read())
                    t.save(path, auto_lineup=False)
                lines.append('%s: %d changed, %d/%d matched%s' % (
                    t.name, ch, m, len(t.players), ' (open: save it yourself)' if ch and open_one else ''))
            except Exception as e:
                lines.append('%s: error %s' % (os.path.basename(path), e))
        self.config(cursor='')
        self._season_ids = None
        self.render_team()
        messagebox.showinfo('Nationalities updated', '%d players changed.\n\n%s%s' % (
            total, '\n'.join(lines), '\n\nUnknown codes: %s' % ', '.join(sorted(unk_all)) if unk_all else ''))

    def import_roster(self):
        if not self.team:
            messagebox.showinfo('Open a team first', 'Open the team (or a template .ted) you want to fill, then import its roster.')
            return
        ImportDialog(self)

    # ------------------------------------------------------------ batch
    def open_batch(self):
        BatchWindow(self)

    # ------------------------------------------------------------ misc
    def toast(self, msg, color=None):
        self.status.set(_(msg))

    def _persist(self):
        self.settings['auto_lineup'] = self.auto_lineup.get()
        save_settings(self.settings)
        if self.nb.index('current') == 1:
            self.draw_pitch()

    def on_close(self):
        if self.confirm_discard():
            self.destroy()


# ---------------------------------------------------------------- import dialog
class ImportDialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title('Import roster')
        self.configure(bg=CARD)
        self.geometry('640x560')
        self.transient(app)
        self.rows = []
        w = ttk.Frame(self, style='Card.TFrame')
        w.pack(fill='both', expand=True, padx=22, pady=18)
        ttk.Label(w, text='Replace this squad from a roster file', style='H2.TLabel').pack(anchor='w')
        ttk.Label(w, text='CSV or Excel with Player Name, Position and Jersey columns (Team Name, Nationality, Age, '
                          'Height, Weight and Foot optional; nationality as KEN, GHA, COD or a country name). '
                          'Returning players keep their IDs; others reuse IDs freed from this squad, then get new IDs. '
                          'The team name, kits, emblem and stadium stay as they are.',
                  style='Muted.TLabel', wraplength=590).pack(anchor='w', pady=(2, 12))
        fr = ttk.Frame(w, style='Card.TFrame')
        fr.pack(fill='x')
        self.v_file = tk.StringVar(value=rpath(app.cfg.get('roster')))
        ttk.Entry(fr, textvariable=self.v_file).pack(side='left', fill='x', expand=True)
        ttk.Button(fr, text='Browse…', command=self.browse).pack(side='left', padx=(8, 0))
        ttk.Button(fr, text='Load', command=self.load_file).pack(side='left', padx=(8, 0))
        ttk.Button(fr, text='Paste text…', command=self.paste).pack(side='left', padx=(8, 0))
        g = ttk.Frame(w, style='Card.TFrame')
        g.pack(fill='x', pady=(14, 0))
        ttk.Label(g, text='TEAM IN FILE', style='Cap.TLabel').grid(row=0, column=0, sticky='w')
        self.v_team = tk.StringVar()
        self.cb = ttk.Combobox(g, textvariable=self.v_team, state='readonly', width=34)
        self.cb.grid(row=1, column=0, sticky='w')
        self.cb.bind('<<ComboboxSelected>>', lambda e: self.preview())
        self.tv = {k: tk.StringVar() for k in ('G', 'D', 'M', 'F', 'OVR', 'cap')}
        tg = ttk.Frame(w, style='Card.TFrame')
        tg.pack(fill='x', pady=(14, 0))
        for j, (k, lbl) in enumerate([('G', 'GK'), ('D', 'DEF'), ('M', 'MID'), ('F', 'FWD'), ('OVR', 'Team OVR'), ('cap', 'Max')]):
            ttk.Label(tg, text=_(lbl).upper(), style='Cap.TLabel').grid(row=0, column=j, sticky='w', padx=(0, 12))
            ttk.Spinbox(tg, from_=40, to=99, textvariable=self.tv[k], width=7).grid(row=1, column=j, sticky='w', padx=(0, 12))
        a = app.team.averages()
        t = app.cfg_team()
        for k, ck in (('G', 'gk'), ('D', 'def'), ('M', 'mid'), ('F', 'fwd'), ('OVR', 'ovr')):
            self.tv[k].set(str(t[ck]) if t and t.get(ck) else '%.0f' % (a[k] or 60))
        self.tv['cap'].set(str(app.cfg.get('league_cap') or 99))
        self.use_ref = tk.BooleanVar(value=True)
        ttk.Checkbutton(w, text='Also match returning players from the reference season',
                        variable=self.use_ref).pack(anchor='w', pady=(12, 0))
        self.nat_only = tk.BooleanVar(value=False)
        ttk.Checkbutton(w, text='Only update nationalities (keep this squad, match players by name)',
                        variable=self.nat_only, command=self.preview).pack(anchor='w', pady=(4, 0))
        self.prev = tk.Text(w, height=9, relief='flat', bg=ROW_ALT, font=(FONT, 9), highlightthickness=1,
                            highlightbackground=BORDER)
        self.prev.pack(fill='both', expand=True, pady=(12, 0))
        bb = ttk.Frame(w, style='Card.TFrame')
        bb.pack(fill='x', pady=(12, 0))
        ttk.Button(bb, text='Import', style='Accent.TButton', command=self.do_import).pack(side='right')
        ttk.Button(bb, text='Cancel', command=self.destroy).pack(side='right', padx=8)
        if self.v_file.get() and os.path.exists(self.v_file.get()):
            self.load_file()

    def paste(self):
        txt = PasteDialog.ask(self)
        if not txt:
            return
        name = self.app.team.name or 'Pasted'
        self.rows = parse_pasted(txt, name)
        if not self.rows:
            messagebox.showinfo('Nothing found', 'No players found in the pasted text.', parent=self)
            return
        self.v_file.set('(pasted text)')
        self.cb['values'] = [name]
        self.v_team.set(name)
        self.preview()

    def browse(self):
        p = filedialog.askopenfilename(parent=self, title='Roster file', initialdir=ROOT_DIR,
                                       filetypes=[('Roster', '*.csv *.xlsx *.xlsm'), ('All files', '*.*')])
        if p:
            self.v_file.set(p)
            self.load_file()

    def load_file(self):
        try:
            self.rows = read_roster(self.v_file.get())
        except Exception as e:
            messagebox.showerror('Could not read roster', str(e), parent=self)
            return
        teams = sorted({r['team'] for r in self.rows})
        self.cb['values'] = teams
        guess = None
        if self.app.team.path:
            folder = os.path.basename(os.path.dirname(self.app.team.path))
            guess = next((t for t in teams if t.lower() == folder.lower()), None)
        if not guess:
            mine = batch.team_rows(self.rows, self.app.team, os.path.basename(os.path.dirname(self.app.team.path or '')),
                                   self.app.cfg)
            guess = mine[0]['team'] if mine else None
        guess = guess or next((t for t in teams if t.lower() in (self.app.team.name or '').lower()), None) or teams[0]
        self.v_team.set(guess)
        self.preview()

    def preview(self):
        rows = [r for r in self.rows if r['team'] == self.v_team.get()]
        cnt = {g: sum(1 for r in rows if r['group'] == g) for g in 'GDMF'}
        self.prev.delete('1.0', 'end')
        self.prev.insert('end', '%d players  ·  GK %d  DEF %d  MID %d  FWD %d%s\n\n' % (
            len(rows), cnt['G'], cnt['D'], cnt['M'], cnt['F'],
            '  ·  will be trimmed to %d' % MAX_PLAYERS if len(rows) > MAX_PLAYERS else ''))
        nats = sum(1 for r in rows if r.get('nat'))
        if nats:
            self.prev.insert('end', 'Nationality given for %d players%s\n\n' % (
                nats, '' if all(F.country_id(r['nat']) for r in rows if r.get('nat')) else
                ' (unknown codes: %s)' % ', '.join(sorted({r['nat'] for r in rows if r.get('nat') and not F.country_id(r['nat'])}))))
        for r in rows:
            nat = F.country_label(F.country_id(r['nat'])) if r.get('nat') and F.country_id(r['nat']) else (r.get('nat') or '')
            self.prev.insert('end', '%3s  %-4s %-30s %s\n' % (r['num'] or '', GROUP_NAMES[r['group']], r['name'], nat))

    def do_import(self):
        rows = [dict(r) for r in self.rows if r['team'] == self.v_team.get()]
        if not rows:
            return
        app = self.app
        if self.nat_only.get():
            ch, m, unk, um = batch.update_nationalities(app.team, rows)
            if ch:
                app.team.dirty = True
            app.render_team()
            app.nb.select(app.tab_squad)
            msg = 'Nationality changed for %d of %d matched players.' % (ch, m)
            if um:
                msg += ' Not in the file: %s.' % ', '.join(x.title() for x in um[:6]) + (' …' if len(um) > 6 else '')
            if unk:
                msg += ' Unknown codes: %s.' % ', '.join(unk)
            app.toast(msg + (' Save to write the file.' if ch else ''))
            self.destroy()
            return
        try:
            tg = {g: float(self.tv[g].get()) for g in 'GDMF'}
            ovr = float(self.tv['OVR'].get()) if self.tv['OVR'].get() else None
            cap = float(self.tv['cap'].get()) if self.tv['cap'].get() else None
        except ValueError:
            messagebox.showwarning('Targets', 'Targets must be numbers.', parent=self)
            return
        self.config(cursor='watch')
        self.update()
        try:
            sids = app.season_ids(True) if app.season_dir else {}
            me = os.path.normcase(app.team.path or '')
            taken = {pid for pid, paths in sids.items() if any(os.path.normcase(x) != me for x in paths)}
            refs = list(app.team.players)
            ref_dir = rpath(app.cfg.get('reference_folder'))
            if self.use_ref.get() and ref_dir and os.path.isdir(ref_dir):
                allp, teds = batch.reference_index(ref_dir)
                refs += [teds[a[3]].players[a[4]] for a in allp]
            n = max([FIRST_NEW_ID - 1] + [i for i in sids if i >= 0x80000000] +
                    [p.pid for p in refs if p.pid >= 0x80000000]) + 1
            dropped, log = batch.rebuild_team(app.team, rows, tg, ovr, cap, app.parse_fixed(), refs, taken, n)
        except Exception as e:
            self.config(cursor='')
            messagebox.showerror('Import failed', '%s\n\n%s' % (e, traceback.format_exc(limit=2)), parent=self)
            return
        kept = sum(1 for _, s in log if s.startswith('kept'))
        app.sel_index = None
        app.render_team()
        app.nb.select(app.tab_squad)
        msg = 'Imported %d players (%d returning with their IDs).' % (len(log), kept)
        if dropped:
            msg += ' Trimmed: %s.' % ', '.join(dropped)
        app.toast(msg + ' Review, then Save.')
        self.destroy()


# ---------------------------------------------------------------- batch window
class BatchWindow(tk.Toplevel):
    COLS = ('folder', 'base', 'name', 'short', 'gk', 'def', 'mid', 'fwd', 'ovr')

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.cfg = json.loads(json.dumps(app.cfg))
        self.title('Batch build season')
        self.configure(bg=BG)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry('%dx%d+20+10' % (min(1180, sw - 40), min(780, sh - 80)))
        self.transient(app)
        self.q = queue.Queue()
        oc, w = card(self)
        oc.pack(fill='both', expand=True, padx=16, pady=16)
        hdr = ttk.Frame(w, style='Card.TFrame')
        hdr.pack(fill='x', padx=20, pady=(16, 6))
        ttk.Label(hdr, text='Batch build a season', style='H2.TLabel').pack(anchor='w')
        ttk.Label(hdr, text='Builds every team below from its base club in the reference season and the roster file, '
                            'then writes the .ted files, an ID registry and the competition (.ced) files to the output folder.',
                  style='Muted.TLabel', wraplength=1080).pack(anchor='w')

        g = ttk.Frame(w, style='Card.TFrame')
        g.pack(fill='x', padx=20, pady=(8, 0))
        self.pv = {}
        fields = [('reference_folder', 'Reference season (templates & IDs)', 'dir'),
                  ('output_folder', 'Output season folder', 'dir'),
                  ('roster', 'Roster file (CSV / Excel)', 'file')]
        for i, (k, lbl, kind) in enumerate(fields):
            ttk.Label(g, text=lbl, style='Muted.TLabel').grid(row=i, column=0, sticky='w', pady=3)
            v = tk.StringVar(value=self.cfg.get(k, ''))
            self.pv[k] = v
            ttk.Entry(g, textvariable=v, width=80).grid(row=i, column=1, sticky='ew', padx=10)
            ttk.Button(g, text='Browse…', command=lambda k=k, kind=kind: self.browse(k, kind)).grid(row=i, column=2)
        g.columnconfigure(1, weight=1)
        opts = ttk.Frame(w, style='Card.TFrame')
        opts.pack(fill='x', padx=20, pady=(8, 0))
        self.v_suffix = tk.StringVar(value=self.cfg.get('suffix', ''))
        self.v_cap = tk.StringVar(value=str(self.cfg.get('league_cap', 99)))
        self.v_reg = tk.StringVar(value=self.cfg.get('registry', ''))
        self.v_ced = tk.BooleanVar(value=self.cfg.get('copy_ceds', True))
        for lbl, var, wd in (('File suffix', self.v_suffix, 6), ('League max rating', self.v_cap, 6), ('ID registry file', self.v_reg, 26)):
            ttk.Label(opts, text=lbl, style='Muted.TLabel').pack(side='left')
            ttk.Entry(opts, textvariable=var, width=wd).pack(side='left', padx=(6, 18))
        opts2 = ttk.Frame(w, style='Card.TFrame')
        opts2.pack(fill='x', padx=20, pady=(6, 0))
        ttk.Checkbutton(opts2, text='Copy .ced competition files', variable=self.v_ced).pack(side='left')
        self.v_faces = tk.BooleanVar(value=self.cfg.get('unique_faces', True))
        ttk.Checkbutton(opts2, text='Give new players their own faces (from the reference season)',
                        variable=self.v_faces).pack(side='left', padx=(18, 0))

        mid = ttk.Frame(w, style='Card.TFrame')
        mid.pack(fill='both', expand=True, padx=20, pady=(12, 0))
        tl = ttk.Frame(mid, style='Card.TFrame')
        tl.pack(side='left', fill='both', expand=True)
        heads = {'folder': 'Team folder', 'base': 'Base club (reference)', 'name': 'Rename to', 'short': 'Short',
                 'gk': 'GK', 'def': 'DEF', 'mid': 'MID', 'fwd': 'FWD', 'ovr': 'OVR'}
        self.tree = ttk.Treeview(tl, columns=self.COLS, show='headings', height=8)
        for c in self.COLS:
            self.tree.heading(c, text=heads[c])
            wide = c in ('folder', 'base', 'name')
            self.tree.column(c, width=170 if wide else 54, anchor='w' if wide else 'center', stretch=wide)
        sb = ttk.Scrollbar(tl, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        sb.pack(side='left', fill='y')
        self.tree.bind('<Double-1>', self.edit_cell)
        self.tree.tag_configure('odd', background=ROW_ALT)
        side = ttk.Frame(mid, style='Card.TFrame', width=290)
        side.pack(side='left', fill='y', padx=(16, 0))
        side.pack_propagate(False)
        ttk.Label(side, text='Double-click a cell to edit it.', style='Muted.TLabel', wraplength=150, justify='left').pack(anchor='w')
        ttk.Button(side, text='Add team', command=self.add_row).pack(fill='x', pady=(8, 4))
        ttk.Button(side, text='Remove team', style='Danger.TButton', command=self.del_row).pack(fill='x')
        ttk.Label(side, text='FIXED RATINGS  (NAME = rating)', style='Cap.TLabel', wraplength=150, justify='left').pack(anchor='w', pady=(14, 4))
        self.sp = tk.Text(side, height=4, relief='flat', bg=ROW_ALT, font=(FONT, 9), highlightthickness=1,
                          highlightbackground=BORDER)
        self.sp.pack(fill='x')
        self.sp.insert('1.0', '\n'.join('%s = %s' % kv for kv in self.cfg.get('special_players', {}).items()))
        ttk.Label(side, text='FORCED IDS  (NAME = player id)', style='Cap.TLabel', wraplength=150, justify='left').pack(anchor='w', pady=(10, 4))
        self.mi = tk.Text(side, height=3, relief='flat', bg=ROW_ALT, font=(FONT, 9), highlightthickness=1,
                          highlightbackground=BORDER)
        self.mi.pack(fill='x')
        self.mi.insert('1.0', '\n'.join('%s = %s' % kv for kv in self.cfg.get('manual_ids', {}).items()))
        self.fill()

        bot = ttk.Frame(w, style='Card.TFrame')
        bot.pack(fill='both', padx=20, pady=(12, 16))
        bar = ttk.Frame(bot, style='Card.TFrame')
        bar.pack(fill='x')
        self.run_btn = ttk.Button(bar, text='Build all teams', style='Accent.TButton', command=self.run)
        self.run_btn.pack(side='right')
        ttk.Button(bar, text='Save settings', command=self.save_cfg).pack(side='right', padx=8)
        self.pb = ttk.Progressbar(bar, mode='indeterminate', length=200)
        self.pb.pack(side='left')
        self.log = tk.Text(bot, height=7, relief='flat', bg=CODE_BG, fg=CODE_FG, font=('Consolas', 9),
                           insertbackground='white', highlightthickness=0, padx=10, pady=8)
        self.log.pack(fill='both', expand=True, pady=(10, 0))

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        for i, t in enumerate(self.cfg.get('teams', [])):
            self.tree.insert('', 'end', iid=str(i), values=[t.get(c) if t.get(c) is not None else '' for c in self.COLS],
                             tags=['odd'] if i % 2 else [])

    def browse(self, k, kind):
        init = rpath(self.pv[k].get()) or ROOT_DIR
        if kind == 'dir':
            p = filedialog.askdirectory(parent=self, initialdir=init if os.path.isdir(init) else ROOT_DIR)
        else:
            p = filedialog.askopenfilename(parent=self, initialdir=os.path.dirname(init),
                                           filetypes=[('Roster', '*.csv *.xlsx *.xlsm'), ('All files', '*.*')])
        if p:
            try:
                rel = os.path.relpath(p, ROOT_DIR)
                p = rel if not rel.startswith('..') else p
            except ValueError:
                pass
            self.pv[k].set(p)

    def edit_cell(self, e):
        row, col = self.tree.identify_row(e.y), self.tree.identify_column(e.x)
        if not row or not col:
            return
        ci = int(col[1:]) - 1
        key = self.COLS[ci]
        x, y, wd, ht = self.tree.bbox(row, col)
        t = self.cfg['teams'][int(row)]
        v = tk.StringVar(value='' if t.get(key) is None else str(t.get(key)))
        if key == 'base':
            ref = rpath(self.pv['reference_folder'].get())
            vals = sorted(d for d in os.listdir(ref) if os.path.isdir(os.path.join(ref, d))) if os.path.isdir(ref) else []
            ed = ttk.Combobox(self.tree, textvariable=v, values=vals)
        else:
            ed = ttk.Entry(self.tree, textvariable=v)
        ed.place(x=x, y=y, width=max(wd, 70), height=ht)
        ed.focus_set()

        def commit(_e=None):
            s = v.get().strip()
            if key in ('gk', 'def', 'mid', 'fwd', 'ovr'):
                try:
                    t[key] = int(float(s)) if s else None
                except ValueError:
                    pass
            else:
                t[key] = s or None
            ed.destroy()
            self.fill()
        ed.bind('<Return>', commit)
        ed.bind('<FocusOut>', commit)
        ed.bind('<Escape>', lambda _: ed.destroy())

    def add_row(self):
        self.cfg.setdefault('teams', []).append(dict(folder='New Team', base='', name=None, short=None,
                                                     gk=62, **{'def': 62}, mid=62, fwd=62, ovr=62))
        self.fill()

    def del_row(self):
        s = self.tree.selection()
        if s and messagebox.askyesno('Remove team', 'Remove this team from the batch?', parent=self):
            del self.cfg['teams'][int(s[0])]
            self.fill()

    def _kv(self, txt, cast):
        out = {}
        for ln in txt.get('1.0', 'end').splitlines():
            if '=' in ln:
                k, v = ln.rsplit('=', 1)
                try:
                    out[k.strip().upper()] = cast(v.strip())
                except ValueError:
                    pass
        return out

    def collect(self):
        for k, v in self.pv.items():
            self.cfg[k] = v.get().strip()
        self.cfg['suffix'] = self.v_suffix.get().strip()
        self.cfg['registry'] = self.v_reg.get().strip()
        self.cfg['copy_ceds'] = self.v_ced.get()
        self.cfg['unique_faces'] = self.v_faces.get()
        try:
            self.cfg['league_cap'] = float(self.v_cap.get())
            if self.cfg['league_cap'].is_integer():
                self.cfg['league_cap'] = int(self.cfg['league_cap'])
        except ValueError:
            self.cfg['league_cap'] = None
        self.cfg['special_players'] = self._kv(self.sp, float)
        self.cfg['manual_ids'] = self._kv(self.mi, int)
        return self.cfg

    def save_cfg(self):
        self.collect()
        batch.save_config(self.cfg, CONFIG_PATH)
        self.app.cfg = json.loads(json.dumps(self.cfg))
        self.app.toast('Batch settings saved to teams_config.json')
        self.write('Settings saved to %s\n' % CONFIG_PATH)

    def write(self, s):
        self.log.insert('end', s)
        self.log.see('end')

    def run(self):
        cfg = self.collect()
        out = rpath(cfg['output_folder'])
        existing = [t for t in cfg['teams'] if os.path.exists(os.path.join(out, t['folder'], batch.team_filename(t['folder'], cfg['suffix'])))]
        if existing and not messagebox.askyesno(
                'Overwrite files?', '%d team file(s) already exist in %s and will be replaced.\n\n'
                'Tip: the Squad editor keeps a .bak of a file the first time you save it; the batch build does not. '
                'Continue?' % (len(existing), os.path.basename(out)), parent=self):
            return
        self.run_btn.state(['disabled'])
        self.pb.start(12)
        self.log.delete('1.0', 'end')

        def work():
            try:
                rep, reg = batch.build_season(cfg, ROOT_DIR, log=lambda s: self.q.put(s + '\n'))
                self.q.put(('done', len(rep), len(reg)))
            except Exception as e:
                self.q.put('\nERROR: %s\n' % e)
                self.q.put(('fail',))
        threading.Thread(target=work, daemon=True).start()
        self.after(80, self.poll)

    def poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                if isinstance(m, tuple):
                    self.pb.stop()
                    self.run_btn.state(['!disabled'])
                    if m[0] == 'done':
                        self.app.cfg = json.loads(json.dumps(self.cfg))
                        out = rpath(self.cfg['output_folder'])
                        self.app.open_season(out)
                        if self.app.team and self.app.team.path and os.path.exists(self.app.team.path) and not self.app.team.dirty:
                            self.app.load(self.app.team.path)
                        self.app.toast('Batch build finished: %d teams, %d players.' % (m[1], m[2]), OK)
                    return
                self.write(m)
        except queue.Empty:
            pass
        self.after(80, self.poll)


# ---------------------------------------------------------------- paste dialog
class PasteDialog(tk.Toplevel):
    @classmethod
    def ask(cls, parent):
        d = cls(parent)
        parent.wait_window(d)
        return d.result

    def __init__(self, parent):
        super().__init__(parent)
        self.result = None
        self.title('Paste a squad')
        self.configure(bg=CARD)
        self.geometry('620x460')
        self.transient(parent)
        w = ttk.Frame(self, style='Card.TFrame')
        w.pack(fill='both', expand=True, padx=20, pady=16)
        ttk.Label(w, text='Paste a squad', style='H2.TLabel').pack(anchor='w')
        ttk.Label(w, text='Either a table copied from Excel or a web page (with a header row such as Player / '
                          'Position / Number / Age / Nationality), or one player per line, e.g. "10 John Doe CF 24".',
                  style='Muted.TLabel', wraplength=570).pack(anchor='w', pady=(2, 8))
        self.txt = tk.Text(w, relief='flat', bg=ROW_ALT, font=(FONT, 10), highlightthickness=1,
                           highlightbackground=BORDER, highlightcolor=ACCENT)
        self.txt.pack(fill='both', expand=True)
        try:
            clip = self.clipboard_get()
            if clip and len(clip) < 200000:
                self.txt.insert('1.0', clip)
        except tk.TclError:
            pass
        bb = ttk.Frame(w, style='Card.TFrame')
        bb.pack(fill='x', pady=(10, 0))
        ttk.Button(bb, text='Use this', style='Accent.TButton', command=self.ok).pack(side='right')
        ttk.Button(bb, text='Cancel', command=self.destroy).pack(side='right', padx=8)
        self.grab_set()

    def ok(self):
        self.result = self.txt.get('1.0', 'end').strip()
        self.destroy()


# ---------------------------------------------------------------- attributes dialog
class AttributesDialog(tk.Toplevel):
    def __init__(self, app, player):
        super().__init__(app)
        self.app, self.p = app, player
        self.title('Attributes · %s' % player.name.title())
        self.configure(bg=CARD)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry('%dx%d+60+30' % (min(860, sw - 80), min(640, sh - 80)))
        self.transient(app)
        top = ttk.Frame(self, style='Card.TFrame')
        top.pack(fill='x', padx=20, pady=(14, 0))
        ttk.Label(top, text=player.name.title(), style='Title.TLabel').pack(side='left')
        self.live = ttk.Label(top, text='', style='Muted.TLabel')
        self.live.pack(side='left', padx=16, pady=(8, 0))
        nb = ttk.Notebook(self)
        nb.pack(fill='both', expand=True, padx=20, pady=10)

        # stats
        ts = ttk.Frame(nb, style='Card.TFrame')
        nb.add(ts, text='Stats')
        self.sv = {}
        for i, (k, lbl) in enumerate(F.STAT_LABELS):
            r, c = i % 9, i // 9
            ttk.Label(ts, text=lbl, style='Muted.TLabel').grid(row=r, column=2 * c, sticky='w', padx=(16, 6), pady=4)
            v = tk.StringVar(value=str(player.stat(k)))
            sp = ttk.Spinbox(ts, from_=40, to=99, textvariable=v, width=5, command=self.update_live)
            sp.grid(row=r, column=2 * c + 1, sticky='w', pady=4)
            sp.bind('<KeyRelease>', lambda e: self.update_live())
            self.sv[k] = v
        sb = ttk.Frame(ts, style='Card.TFrame')
        sb.grid(row=10, column=0, columnspan=6, sticky='w', padx=16, pady=(14, 0))
        ttk.Label(sb, text='Shift all field stats by', style='Muted.TLabel').pack(side='left')
        self.shift = tk.StringVar(value='1')
        ttk.Spinbox(sb, from_=-20, to=20, textvariable=self.shift, width=4).pack(side='left', padx=6)
        ttk.Button(sb, text='Apply shift', command=self.do_shift).pack(side='left')

        # positions
        tp = ttk.Frame(nb, style='Card.TFrame')
        nb.add(tp, text='Positions')
        ttk.Label(tp, text='Proficiency per position: A = natural, B = can play, C = not suited.',
                  style='Muted.TLabel').grid(row=0, column=0, columnspan=8, sticky='w', padx=16, pady=(12, 6))
        self.pv = {}
        for i, ps in enumerate(POS):
            r, c = 1 + i // 4, i % 4
            ttk.Label(tp, text=ps, style='Card.TLabel', font=(FONT_SB, 10)).grid(row=r, column=2 * c, sticky='e', padx=(16, 6), pady=6)
            v = tk.StringVar(value=F.PROF[F.pos_rating(player, ps)])
            ttk.Combobox(tp, values=F.PROF, textvariable=v, state='readonly', width=4).grid(row=r, column=2 * c + 1, sticky='w')
            self.pv[ps] = v

        # skills
        tk_ = ttk.Frame(nb, style='Card.TFrame')
        nb.add(tk_, text='Skills & COM styles')
        self.kv = {}
        for i, (n, b, bit) in enumerate(F.SKILLS):
            v = tk.BooleanVar(value=F.get_flag(player, b, bit))
            ttk.Checkbutton(tk_, text=n, variable=v).grid(row=i % 14, column=i // 14, sticky='w', padx=(16, 4), pady=1)
            self.kv[(b, bit)] = v
        ttk.Label(tk_, text='COM PLAYING STYLES', style='Cap.TLabel').grid(row=0, column=3, sticky='w', padx=(24, 0))
        for i, (n, b, bit) in enumerate(F.COM_STYLES):
            v = tk.BooleanVar(value=F.get_flag(player, b, bit))
            ttk.Checkbutton(tk_, text=n, variable=v).grid(row=i + 1, column=3, sticky='w', padx=(24, 4), pady=1)
            self.kv[(b, bit)] = v

        # profile
        tpr = ttk.Frame(nb, style='Card.TFrame')
        nb.add(tpr, text='Style & condition')
        self.fv = {}
        style_i = F.get(player, 'playingStyle')
        self.style_choices = i18n.Choices(F.PLAYING_STYLES)
        self.v_style = tk.StringVar(value=_(F.PLAYING_STYLES[style_i] if style_i < len(F.PLAYING_STYLES) else 'None'))
        ttk.Label(tpr, text='Playing style', style='Muted.TLabel').grid(row=0, column=0, sticky='w', padx=16, pady=(14, 4))
        ttk.Combobox(tpr, values=self.style_choices.labels, textvariable=self.v_style, state='readonly', width=26).grid(row=0, column=1, sticky='w', pady=(14, 4))
        ttk.Button(tpr, text='Suggest for position', command=self.suggest_style).grid(row=0, column=2, sticky='w', padx=8, pady=(14, 4))
        rows = [('form', 'Form (1-8)'), ('injuryResistance', 'Injury resistance (1-3)'),
                ('weakFootUsage', 'Weak foot usage (1-4)'), ('weakFootAccuracy', 'Weak foot accuracy (1-4)'),
                ('reputation', 'Reputation (1-8)')]
        for j, (k, lbl) in enumerate(rows):
            ttk.Label(tpr, text=lbl, style='Muted.TLabel').grid(row=j + 1, column=0, sticky='w', padx=16, pady=4)
            v = tk.StringVar(value=str(F.get(player, k)))
            lo, hi = F.FIELD_LIMITS[k]
            ttk.Spinbox(tpr, from_=lo, to=hi, textvariable=v, width=5).grid(row=j + 1, column=1, sticky='w', pady=4)
            self.fv[k] = v

        bb = ttk.Frame(self, style='Card.TFrame')
        bb.pack(fill='x', padx=20, pady=(0, 14))
        ttk.Button(bb, text='Apply', style='Accent.TButton', command=self.apply).pack(side='right')
        ttk.Button(bb, text='Cancel', command=self.destroy).pack(side='right', padx=8)
        self.update_live()

    def _tmp(self):
        q = self.p.copy()
        from .tedcore import SD, wbits as _w
        for k, v in self.sv.items():
            try:
                val = max(40, min(99, int(v.get())))
            except ValueError:
                continue
            o, b = SD[k]
            _w(q.rec, o, b, 7, val)
        return q

    def update_live(self):
        q = self._tmp()
        self.live.config(text='Rating %.0f  ·  estimated game OVR %.0f  (%s)' % (q.rating, F.est_overall(q), q.pos))

    def do_shift(self):
        try:
            d = int(self.shift.get())
        except ValueError:
            return
        gk = self.p.pos == 'GK'
        from .tedcore import GKS
        for k, v in self.sv.items():
            if gk == (k in GKS):
                try:
                    v.set(str(max(40, min(99, int(v.get()) + d))))
                except ValueError:
                    pass
        self.update_live()

    def suggest_style(self):
        self.v_style.set(_(F.PLAYING_STYLES[F.DEFAULT_STYLE[self.p.pos]]))

    def apply(self):
        q = self._tmp()
        self.p.rec[:] = q.rec
        for ps, v in self.pv.items():
            F.set_pos_rating(self.p, ps, F.PROF.index(v.get()))
        F.set_pos_rating(self.p, self.p.pos, 2)
        for (b, bit), v in self.kv.items():
            F.put_flag(self.p, b, bit, v.get())
        F.put(self.p, 'playingStyle', F.PLAYING_STYLES.index(self.style_choices.value(self.v_style.get())))
        for k, v in self.fv.items():
            try:
                F.put(self.p, k, int(v.get()))
            except ValueError:
                pass
        self.app.team.dirty = True
        self.app.render_team()
        self.app.on_select()
        self.app.toast('Updated attributes of %s' % self.p.name.title())
        self.destroy()


def main():
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        try:
            # own taskbar button and icon, not the Python one
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('TEDStudio.App.1')
        except Exception:
            pass
    carry = None
    while True:
        app = App(carry)
        app.mainloop()
        carry = app._carry
        if not carry:
            break


if __name__ == '__main__':
    main()
