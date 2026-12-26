"""Interface languages: English, Spanish, French and Portuguese.

The program is written in English.  Every piece of text that reaches the
screen through Tk (widget and menu labels, notebook tabs, tree headings and
cells, canvas text, text boxes, window titles, message boxes and file
dialogs) is looked up in the catalogue of the chosen language:

* an exact match is replaced by its translation;
* otherwise templates with {0}, {1}... stand for the changing parts, e.g.
  "Saved {0}" -> "Guardado {0}"; the parts themselves are looked up too;
* text with several lines is tried as a whole, then line by line.

Text that has no entry stays in English, so a missing translation never
breaks anything.  Catalogues live in tedstudio/locale/<code>.json.
"""
import json
import os
import re

LANGS = [('en', 'English'), ('es', 'Español'), ('fr', 'Français'), ('pt', 'Português')]
LOCALE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'locale')

_lang = 'en'
_exact = {}
_tmpl = {}          # first 2 letters of the literal prefix -> [(regex, template_out)]
_tmpl_any = []      # templates that start with a placeholder
_installed = False
_PH = re.compile(r'\{(\d+)\}')


def language():
    return _lang


def load(code):
    """Switch the catalogue (takes effect for text shown from now on)."""
    global _lang, _exact, _tmpl, _tmpl_any
    _exact, _tmpl, _tmpl_any = {}, {}, []
    _lang = code if code in dict(LANGS) else 'en'
    if _lang == 'en':
        return
    try:
        with open(os.path.join(LOCALE_DIR, _lang + '.json'), encoding='utf-8') as f:
            cat = json.load(f)
    except Exception:
        cat = {}
    for src, dst in cat.items():
        if not dst or src.startswith('//'):
            continue
        if _PH.search(src):
            parts = _PH.split(src)
            rx = ''
            for i, p in enumerate(parts):
                rx += re.escape(p) if i % 2 == 0 else '(?P<g%s>.*?)' % p
            entry = (re.compile('^' + rx + '$', re.S), dst)
            lead = parts[0]
            if len(lead) >= 2:
                _tmpl.setdefault(lead[:2], []).append(entry)
            else:
                _tmpl_any.append(entry)
        else:
            _exact[src] = dst
    # longest literal text first, so specific templates win over general ones
    lit = lambda e: -len(re.sub(r'\(\?P<g\d+>\.\*\?\)', '', e[0].pattern))
    for k in _tmpl:
        _tmpl[k].sort(key=lit)
    _tmpl_any.sort(key=lit)


def _(s):
    """Translate one string (unchanged in English or when there is no entry)."""
    if _lang == 'en' or not isinstance(s, str) or not s:
        return s
    t = _exact.get(s)
    if t is not None:
        return t
    if not any(c.isalpha() for c in s):
        return s
    if '\n' in s:
        t = _template(s)
        if t is not None:
            return t
        lines = s.split('\n')
        out = [_line(l) for l in lines]
        return '\n'.join(out) if out != lines else s
    return _line(s)


_LEAD = re.compile(r'^([^\w"(\[]*)(.*?)(\s*)$', re.S)
_SENT = re.compile(r'(?<=[.!?:;])\s+(?=[A-Z(])')


def _line(l):
    """One line: whole, then without leading bullets or spaces, then sentence by sentence."""
    if not l.strip():
        return l
    t = _exact.get(l)
    if t is None:
        t = _template(l)
    if t is not None:
        return t
    m = _LEAD.match(l)
    lead, body, tail = m.group(1), m.group(2), m.group(3)
    if lead or tail:
        t = _exact.get(body)
        if t is None:
            t = _template(body)
        if t is not None:
            return lead + t + tail
    parts = _SENT.split(body)
    if len(parts) > 1:
        out = [_exact.get(p) or _template(p) or p for p in parts]
        if out != parts:
            return lead + ' '.join(out) + tail
    return l


def _template(s):
    for rx, out in _tmpl.get(s[:2], []) + _tmpl_any:
        m = rx.match(s)
        if m:
            vals = {k[1:]: _exact.get(v, v) for k, v in m.groupdict().items()}
            return _PH.sub(lambda g: vals.get(g.group(1), ''), out)
    return None


def tr_list(items):
    return [_(x) for x in items]


class Choices:
    """English values shown translated in a combobox: shown(v) / value(text)."""

    def __init__(self, values):
        self.values = list(values)
        self.labels = [_(v) for v in self.values]
        self._back = {l: v for v, l in zip(self.values, self.labels)}
        self._back.update({v.lower(): v for v in self.values})
        self._back.update({l.lower(): v for v, l in zip(self.values, self.labels)})

    def shown(self, v):
        return _(v) if isinstance(v, str) else v

    def value(self, text):
        return self._back.get(text, self._back.get((text or '').strip().lower(), text))


# ---------------------------------------------------------------- Tk hooks
def install():
    """Patch tkinter once so that text on its way to Tk is translated."""
    global _installed
    if _installed:
        return
    _installed = True
    import tkinter as tk
    from tkinter import ttk, messagebox, commondialog

    keys = ('text', 'label')

    def fix(d):
        if not d or _lang == 'en':
            return d
        hit = [k for k in keys if isinstance(d.get(k), str)]
        if not hit:
            return d
        d = dict(d)
        for k in hit:
            d[k] = _(d[k])
        return d

    orig_options = tk.Misc._options

    def _options(self, cnf, kw=None):
        if isinstance(cnf, dict):
            cnf = fix(cnf)
        if kw:
            kw = fix(kw)
        return orig_options(self, cnf, kw)
    tk.Misc._options = _options

    orig_fmt = ttk._format_optdict

    def _format_optdict(optdict, script=False, ignore=None):
        if optdict and _lang != 'en':
            optdict = fix(optdict)
            v = optdict.get('values')
            if isinstance(v, (list, tuple)) and any(isinstance(x, str) for x in v):
                optdict = dict(optdict)
                optdict['values'] = [_cell(x) for x in v]
        return orig_fmt(optdict, script, ignore)
    ttk._format_optdict = _format_optdict

    orig_title = tk.Wm.wm_title

    def wm_title(self, string=None):
        return orig_title(self, _(string) if string else string)
    tk.Wm.wm_title = tk.Wm.title = wm_title

    orig_show = messagebox._show

    def _show(title=None, message=None, _icon=None, _type=None, **options):
        if 'detail' in options:
            options['detail'] = _(options['detail'])
        return orig_show(_(title), _(message), _icon, _type, **options)
    messagebox._show = _show

    orig_dlg = commondialog.Dialog.show

    def show(self, **options):
        o = self.options
        o.update(options)
        if isinstance(o.get('title'), str):
            o['title'] = _(o['title'])
        ft = o.get('filetypes')
        if ft:
            o['filetypes'] = [(_(a), b) if isinstance(a, str) else (a, b) for a, b in ft]
        return orig_dlg(self)
    commondialog.Dialog.show = show

    orig_insert = tk.Text.insert

    def insert(self, index, chars, *args):
        if _lang != 'en' and isinstance(chars, str) and not getattr(self, 'no_translate', False):
            chars = _(chars)
        return orig_insert(self, index, chars, *args)
    tk.Text.insert = insert


def _cell(x):
    """Tree cells: only whole known phrases (names and numbers stay as they are)."""
    if not isinstance(x, str) or not x:
        return x
    t = _exact.get(x)
    if t is not None:
        return t
    if any(c.isalpha() for c in x) and ' ' in x or '(' in x:
        return _template(x) or x
    return x
