"""Hover tooltips for TED Studio.

install(root) binds once per widget class, so every button, checkbox, tab and
dialog (including ones opened later) gets its tip from TIPS by its text.
A widget can carry its own tip: tip(widget, 'text') or widget._tip = 'text'.
"""
import tkinter as tk

DELAY_MS = 450
BG, FG = '#161A23', '#FFFFFF'     # set by the app's colour mode
WRAP = 320

# button / checkbox / radio / menu-button text -> what it does
TIPS = {
    # top bar
    'Tools': 'More tools: paste a squad, update nationalities for the whole season, export JSON, '
             'decrypt or encrypt a .ted.',
    'Textures…': 'Open the texture converter: turn PNG kits and badges into DDS or FTEX for the game, or back into PNG.',
    'Open season folder…': 'Pick a season folder (one sub-folder per team). Its .ted files are listed on the left.',
    'Open .ted…': 'Open a single PES 2021 team file (Ctrl+O).',
    'Batch build season…': 'Rebuild every team of a season from the roster file and the reference season: '
                           'IDs, ratings, positions, shirt names and lineups.',
    # header
    'Import roster…': "Replace this team's squad from a CSV/Excel roster or pasted text, or only update "
                      "nationalities. Club, kits and badge stay as they are.",
    'Export CSV': "Save this squad (numbers, names, positions, ratings, IDs) as a CSV file.",
    'Revert': 'Throw away unsaved changes and reload the file from disk.',
    'Save as…': 'Save this team under a new file name.',
    'Save': 'Write the team to its .ted file (Ctrl+S). A .bak copy is kept the first time.',
    # squad editor
    'Apply changes': 'Write the edits in this panel to the selected player.',
    'Stats, skills & positions…': 'Open the full attribute editor: all stats, position ratings, skills, '
                                  'COM styles, playing style and condition.',
    'Add player': 'Add a new player with a free shirt number and an unused player ID.',
    'Duplicate': 'Copy the selected player (new ID and shirt number).',
    '▲ Move up': 'Move the selected player up the squad list.',
    '▼ Move down': 'Move the selected player down the squad list.',
    'Sort squad': 'Sort the squad by position, then rating.',
    'Remove': 'Remove the selected player from the squad.',
    # lineup
    'Auto-pick XI, captain & set-piece\ntakers when saving':
        'When ticked, the best XI, the captain and the set-piece takers are chosen automatically every '
        'time you save. Untick to keep your own choices.',
    # ratings
    'Load targets from batch config': "Fill the targets with this team's GK/DEF/MID/FWD and OVR values "
                                      "from the batch settings.",
    'Apply targets': 'Re-rate the squad so each position group and the team average hit the targets.',
    "Keep each player's current gap to his group average":
        'Players keep their place in the pecking order: everyone moves up or down by the same amount.',
    'Use a fresh, even spread (±4 around the group target)':
        'Spread ratings evenly around each group target instead of keeping the current gaps.',
    # team tab
    'Apply': 'Apply the values typed above.',
    'Change badge…': 'Pick a PNG for the club badge. It is copied into the team folder and named in the .ted.',
    'Use this file': 'Point the .ted at the logo shown, so the game finds the badge.',
    # faces
    'Browse…': 'Choose a file or folder.',
    "Don't reuse faces already used by other teams in the season folder":
        'Skip faces that another team in this season already uses, so no two players look alike.',
    'Give faces to players without their own': 'Give a real, unused face to every player who shares a '
                                               'face with a team-mate or has a blank one.',
    'New faces for the whole squad': 'Give every player in the squad a new face from the donor teams.',
    # kits
    'Import team kits…': 'Pick several kit PNGs at once. They are filed by name (p1/home, p2/away, '
                         'p3/third, g1/gk) and copied next to the .ted.',
    'Add slot': 'Add a new player or goalkeeper kit slot (up to 5 kits per team).',
    'Import PNG…': 'Choose the PNG texture for the selected kit.',
    'Colours from PNG': 'Read the shirt, shorts and sock colours from the kit picture again.',
    'Tight': 'Show the tight-fitting shirt model.',
    '2D': 'Show the flat kit texture.',
    '3D': 'Show the kit on a 3D player. Drag to turn, mouse wheel to zoom.',
    'Front': 'Look at the kit from the front.',
    'Back': 'Look at the kit from the back.',
    'Side': 'Look at the kit from the side.',
    '¾': 'Three-quarter view.',
    'Spin': 'Turn the player once all the way round.',
    'Save image…': 'Save the current kit preview as a PNG picture.',
    '3D model…': 'Pick the 3D player model: your Okarin Kit Editor zip or a PES kit .glb file.',
    # validation
    'Run checks': 'Check the team again, including player-ID clashes with the other teams in the season folder.',
    'Also check player IDs against the other teams in the season folder':
        'Also look for player IDs used by another team in the season (slower on big seasons).',
    # import / paste dialogs
    'Load': 'Read the roster file named in the box.',
    'Paste text…': 'Paste a squad copied from Excel or a web page, or lines like "10 John Doe CF 24".',
    'Import': 'Import the players shown in the preview into this team.',
    'Also match returning players from the reference season':
        'Players found in the reference season keep their original player ID and face.',
    'Only update nationalities (keep this squad, match players by name)':
        'Leave the squad as it is and only set each player\'s country from the file\'s Nationality column.',
    'Use this': 'Use the pasted text.',
    'Cancel': 'Close without changing anything.',
    # batch window
    'Add team': 'Add a row for another team.',
    'Remove team': 'Remove the selected team row.',
    'Copy .ced competition files': 'Also copy the competition (.ced) files into the new season folder.',
    'Give new players their own faces (from the reference season)':
        'New players get real, unused faces instead of sharing a template face.',
    'Save settings': 'Save these batch settings to teams_config.json.',
    'Build all teams': 'Build every team listed and write the new .ted files and the player-ID registry.',
    # attributes dialog
    'Apply shift': 'Add the number on the left to every field stat (or GK stat for goalkeepers).',
    'Suggest for position': 'Pick a playing style that suits the player\'s position.',
}

TAB_TIPS = {
    'Squad': 'Edit players: names, numbers, positions, ratings, nationality and more.',
    'Lineup preview': 'The starting XI on the pitch, plus captain and set-piece takers.',
    'Ratings': 'Re-rate the whole squad to GK/DEF/MID/FWD and team targets.',
    'Team & set pieces': 'Stadium, coach, club badge, captain and set-piece takers.',
    'Faces': 'Find players who share a face and give them their own.',
    'Kits': "The team's kits: import PNGs and preview them in 3D.",
    'Validation': 'Problems that would stop the file working well in the game.',
    'Stats': 'All 25 player stats.',
    'Positions': 'How well the player plays each position (A, B, C).',
    'Skills & COM styles': 'Skill cards and AI playing styles.',
    'Style & condition': 'Playing style, form, injury resistance, weak foot and reputation.',
}


class _Tip:
    win = None
    after = None
    widget = None


def tip(widget, text):
    """Give one widget its own tooltip."""
    widget._tip = text
    _bind_one(widget)


def _text_of(w):
    t = getattr(w, '_tip', None)
    if t:
        return t
    try:
        txt = str(w.cget('text'))
    except Exception:
        return None
    return _lookup(TIPS, txt) or _lookup(TIPS, txt.strip())


_rev = {}


def _lookup(table, shown):
    """Find a tip by the text on screen, which may be a translation of the key."""
    if shown in table:
        return table[shown]
    from . import i18n
    lang = i18n.language()
    if lang == 'en':
        return None
    key = (id(table), lang)
    if key not in _rev:
        _rev[key] = {i18n._(k): k for k in table}
    k = _rev[key].get(shown)
    return table.get(k) if k else None


def _show(w, text, x, y):
    _hide()
    if not text:
        return
    root = w.winfo_toplevel()
    tw = tk.Toplevel(root)
    tw.wm_overrideredirect(True)
    try:
        tw.wm_attributes('-topmost', True)
    except Exception:
        pass
    f = tk.Frame(tw, bg=BG, bd=0)
    f.pack()
    tk.Label(f, text=text, bg=BG, fg=FG, justify='left', wraplength=WRAP,
             font=('Segoe UI', 9) if root.tk.call('tk', 'windowingsystem') == 'win32' else ('DejaVu Sans', 9),
             padx=9, pady=5).pack()
    tw.update_idletasks()
    sw, sh = tw.winfo_screenwidth(), tw.winfo_screenheight()
    ww, wh = tw.winfo_reqwidth(), tw.winfo_reqheight()
    x = min(max(0, x), sw - ww - 4)
    if y + wh > sh - 4:
        y = y - wh - 34
    tw.wm_geometry('+%d+%d' % (x, y))
    _Tip.win = tw


def _hide(_e=None):
    if _Tip.after is not None and _Tip.widget is not None:
        try:
            _Tip.widget.after_cancel(_Tip.after)
        except Exception:
            pass
    _Tip.after = None
    if _Tip.win is not None:
        try:
            _Tip.win.destroy()
        except Exception:
            pass
        _Tip.win = None


def _enter(e):
    w = e.widget
    if not isinstance(w, tk.Misc):
        return
    text = _text_of(w)
    if not text:
        return
    _hide()
    _Tip.widget = w
    _Tip.after = w.after(DELAY_MS, lambda: _show(w, text, w.winfo_rootx() + 8, w.winfo_rooty() + w.winfo_height() + 6))


def _tab_motion(e):
    nb = e.widget
    try:
        idx = nb.index('@%d,%d' % (e.x, e.y))
        text = _lookup(TAB_TIPS, nb.tab(idx, 'text'))
    except Exception:
        text = None
    if getattr(nb, '_tip_idx', None) == (text and idx):
        return
    nb._tip_idx = text and idx
    _hide()
    if text:
        _Tip.widget = nb
        x, y = nb.winfo_pointerx() + 10, nb.winfo_rooty() + 34
        _Tip.after = nb.after(DELAY_MS, lambda: _show(nb, text, x, y))


def _tab_leave(e):
    e.widget._tip_idx = None
    _hide()


def _bind_one(w):
    if getattr(w, '_tip_bound', False):
        return
    w._tip_bound = True
    w.bind('<Enter>', _enter, add='+')
    w.bind('<Leave>', _hide, add='+')
    w.bind('<ButtonPress>', _hide, add='+')


def install(root):
    """Tooltips for every button-like widget and notebook tab, now and in later dialogs."""
    for cls in ('TButton', 'TMenubutton', 'TCheckbutton', 'TRadiobutton', 'Button', 'Checkbutton'):
        root.bind_class(cls, '<Enter>', _enter, add='+')
        root.bind_class(cls, '<Leave>', _hide, add='+')
        root.bind_class(cls, '<ButtonPress>', _hide, add='+')
    root.bind_class('TNotebook', '<Motion>', _tab_motion, add='+')
    root.bind_class('TNotebook', '<Leave>', _tab_leave, add='+')
    root.bind_class('TNotebook', '<ButtonPress>', _hide, add='+')
