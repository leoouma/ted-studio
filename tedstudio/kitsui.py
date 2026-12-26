"""Kits tab: the team's kit slots, PNG import and the 3D kit preview."""
import math
import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser

from . import kits as K
from . import tedcore as tc
from . import tooltips as TT
from .i18n import _

PART_LABELS = (('shirt', 'Shirt'), ('short', 'Shorts'), ('sock', 'Socks'))
VIEWS = {'Front': (0.0, 0.08), 'Back': (math.pi, 0.08), 'Side': (1.25, 0.05), '¾': (0.6, 0.12)}


class KitsTab:
    def __init__(self, app, parent, pal):
        self.app = app
        self.p = pal
        self.model = None
        self.model_err = None
        self.model_loading = False
        self.mesh = None
        self.mesh_key = None
        self.tex_cache = {}
        self.yaw, self.pitch, self.zoom = 0.0, 0.08, 1.0
        self.sel = None
        self._photo = None
        self._pending = False
        self._drag = None
        self._build(parent)

    # ------------------------------------------------------------ layout
    def _build(self, parent):
        p = self.p
        wrap = ttk.Frame(parent, style='Card.TFrame')
        wrap.pack(fill='both', expand=True, padx=18, pady=12)

        left = ttk.Frame(wrap, style='Card.TFrame', width=440)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        right = ttk.Frame(wrap, style='Card.TFrame')
        right.pack(side='left', fill='both', expand=True, padx=(16, 0))

        bb = ttk.Frame(left, style='Card.TFrame')
        bb.pack(fill='x')
        ttk.Label(bb, text='Team kits', style='H2.TLabel').pack(side='left')
        mb = ttk.Menubutton(bb, text='Add slot')
        m = tk.Menu(mb, tearoff=0, bg=p['CARD'], fg=p['TEXT'], activebackground=p['ACCENT_L'], activeforeground=p['TEXT'])
        m.add_command(label='Player kit', command=lambda: self.add_slot(False))
        m.add_command(label='Goalkeeper kit', command=lambda: self.add_slot(True))
        mb['menu'] = m
        mb.pack(side='right')
        ttk.Button(bb, text='Import team kits…', style='Accent.TButton', command=self.import_many).pack(side='right', padx=6)
        ttk.Label(left, text='Files PNGs by name: p1/home · p2/away · p3/third · g1/gk',
                  style='Muted.TLabel').pack(anchor='w', pady=(4, 6))
        tf = ttk.Frame(left, style='Card.TFrame')
        tf.pack(fill='x')
        self.tree = ttk.Treeview(tf, columns=('kit', 'png', 'st'), show='headings', height=5, selectmode='browse')
        for c, t, w in (('kit', 'Kit', 110), ('png', 'PNG file', 230), ('st', '', 70)):
            self.tree.heading(c, text=t, anchor='w')
            self.tree.column(c, width=w, anchor='w', stretch=(c == 'png'))
        self.tree.tag_configure('miss', foreground=p['WARN'])
        self.tree.tag_configure('empty', foreground=p['SUBTLE'])
        self.tree.pack(fill='x')
        self.tree.bind('<<TreeviewSelect>>', self.on_select)
        TT.tip(self.tree, 'The team\'s kit slots. Click one to edit and preview it.')

        ed = ttk.LabelFrame(left, text='SELECTED KIT', padding=(12, 8))
        ed.pack(fill='x', pady=(10, 0))
        self.ed = ed
        b2 = ttk.Frame(ed, style='Card.TFrame')
        b2.grid(row=2, column=0, columnspan=4, sticky='w')
        self.b_png = ttk.Button(b2, text='Import PNG…', command=self.import_one)
        self.b_png.pack(side='left')
        self.b_auto = ttk.Button(b2, text='Colours from PNG', command=self.auto_colours)
        self.b_auto.pack(side='left', padx=6)
        self.b_del = ttk.Button(b2, text='Remove', style='Danger.TButton', command=self.remove)
        TT.tip(self.b_del, 'Empty the selected kit slot. The PNG file stays in the folder.')
        self.b_del.pack(side='left')
        self.swatches = {}
        sw = ttk.Frame(ed, style='Card.TFrame')
        sw.grid(row=3, column=0, columnspan=4, sticky='w', pady=(6, 0))
        for i, (k, lbl) in enumerate(PART_LABELS):
            ttk.Label(sw, text=lbl, style='Muted.TLabel').grid(row=0, column=i, sticky='w', padx=(0, 14))
            c = tk.Canvas(sw, width=72, height=26, bg=p['CARD'], highlightthickness=1,
                          highlightbackground=p['BORDER'], cursor='hand2')
            c.grid(row=1, column=i, sticky='w', padx=(0, 14))
            c.bind('<Button-1>', lambda e, k=k: self.pick_colour(k))
            TT.tip(c, 'Click to choose the %s colour the game uses for menus and kit clashes.' % lbl.lower())
            self.swatches[k] = c
        ttk.Label(sw, text='Collar', style='Muted.TLabel').grid(row=0, column=3, sticky='w')
        self.v_collar = tk.StringVar()
        sp = ttk.Spinbox(sw, from_=1, to=16, width=4, textvariable=self.v_collar, command=self.set_collar)
        sp.grid(row=1, column=3, sticky='w')
        TT.tip(sp, 'Collar model used in the game (1-16).')
        sp.bind('<Return>', lambda e: self.set_collar())
        sp.bind('<FocusOut>', lambda e: self.set_collar())

        # preview
        bar = ttk.Frame(right, style='Card.TFrame')
        bar.pack(fill='x')
        ttk.Label(bar, text='3D preview', style='H2.TLabel').pack(side='left')
        self.v_mode = tk.StringVar(value='3D')
        for v in ('2D', '3D'):
            ttk.Radiobutton(bar, text=v, value=v, variable=self.v_mode, command=self.redraw).pack(side='right', padx=(6, 0))
        from . import i18n
        self.sleeves = i18n.Choices(('Auto', 'Short sleeves', 'Long sleeves', 'Goalkeeper'))
        self.v_sleeve = tk.StringVar(value=self.sleeves.labels[0])
        cb = ttk.Combobox(bar, textvariable=self.v_sleeve, state='readonly', width=13,
                          values=self.sleeves.labels)
        cb.pack(side='right', padx=(6, 10))
        cb.bind('<<ComboboxSelected>>', lambda e: self.redraw(rebuild=True))
        TT.tip(cb, 'Sleeves on the 3D model. Auto: goalkeeper sleeves for goalkeeper kits, short otherwise.')
        self.v_tight = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text='Tight', variable=self.v_tight, command=lambda: self.redraw(rebuild=True)).pack(side='right')
        vb = ttk.Frame(right, style='Card.TFrame')
        vb.pack(fill='x', pady=(6, 4))
        for name in ('Front', 'Back', 'Side', '¾'):
            ttk.Button(vb, text=name, style='Ghost.TButton', command=lambda n=name: self.set_view(n)).pack(side='left')
        ttk.Button(vb, text='Spin', style='Ghost.TButton', command=self.spin).pack(side='left')
        holder = tk.Frame(right, bg=p['BORDER'])
        holder.pack(fill='both', expand=True)
        self.cv = tk.Canvas(holder, bg=p['PREVIEW_BG'], highlightthickness=0, cursor='fleur')
        self.cv.pack(fill='both', expand=True, padx=1, pady=1)
        self.cv.bind('<Configure>', lambda e: self.redraw())
        TT.tip(self.cv, 'Drag to turn the player, mouse wheel to zoom.')
        self.cv.bind('<ButtonPress-1>', self._press)
        self.cv.bind('<B1-Motion>', self._motion)
        self.cv.bind('<ButtonRelease-1>', self._release)
        self.cv.bind('<MouseWheel>', lambda e: self._zoom(1 if e.delta > 0 else -1))
        self.cv.bind('<Button-4>', lambda e: self._zoom(1))
        self.cv.bind('<Button-5>', lambda e: self._zoom(-1))
        mf = ttk.Frame(right, style='Card.TFrame')
        mf.pack(fill='x', pady=(6, 0))
        ttk.Button(mf, text='3D model…', style='Ghost.TButton', command=self.choose_model).pack(side='right')
        b_conv = ttk.Button(mf, text='To FTEX / DDS…', style='Ghost.TButton', command=self.to_converter)
        b_conv.pack(side='right')
        TT.tip(b_conv, 'Open the texture converter with this kit\'s PNG, to make an FTEX or DDS for the game files.')
        ttk.Button(mf, text='Save image…', style='Ghost.TButton', command=self.save_image).pack(side='right')
        self.model_lbl = ttk.Label(mf, text='', style='Muted.TLabel', wraplength=400)
        self.model_lbl.pack(side='left', fill='x', expand=True)

    # ------------------------------------------------------------ data
    @property
    def team(self):
        return self.app.team

    def team_dir(self):
        t = self.team
        return os.path.dirname(t.path) if t and t.path else None

    def team_label(self):
        d = self.team_dir()
        t = self.team
        if d:
            base = os.path.basename(d)
            season = self.app.season_dir
            # season/<Team folder>/team.ted -> use the folder name, like the existing PNGs
            if season and os.path.normcase(os.path.dirname(d)) == os.path.normcase(season):
                return base
        return (t.name or 'Team').title()

    def slots(self):
        return K.kits(self.team) if self.team else []

    def current(self):
        if self.sel is None or not self.team:
            return None
        k = K.Kit(self.team.u, self.sel)
        return k

    def render(self):
        """Refresh the list (called whenever the team changes)."""
        tr = self.tree
        tr.delete(*tr.get_children())
        if not self.team:
            self._fill_editor(None)
            self.redraw()
            return
        d = self.team_dir()
        for k in self.slots():
            if not k.used:
                tr.insert('', 'end', iid=str(k.slot), values=('Slot %d' % (k.slot + 1), '— empty —', ''), tags=('empty',))
                continue
            img = k.image
            path = K.find_image(d, img) if d else None
            st = 'ok' if path else ('missing' if img else 'no PNG')
            tr.insert('', 'end', iid=str(k.slot), values=(k.label, img or '(colours only)', st),
                      tags=() if path else ('miss',))
        if self.sel is None or not K.Kit(self.team.u, self.sel).used:
            used = [k.slot for k in self.slots() if k.used]
            self.sel = used[0] if used else None
        if self.sel is not None:
            tr.selection_set(str(self.sel))
        self._fill_editor(self.current())
        self.redraw(rebuild=True)

    def _fill_editor(self, k):
        on = bool(k and k.used)
        for b in (self.b_png, self.b_auto, self.b_del):
            b.state(['!disabled'] if on else ['disabled'])
        if not on:
            self.ed.config(text='SELECTED KIT')
            for c in self.swatches.values():
                c.delete('all')
            self.v_collar.set('')
            return
        self.ed.config(text=('%s  ·  SLOT %d  ·  ID %d' % (_(k.label), k.slot + 1, k.uid)).upper())
        for part, c in self.swatches.items():
            c.delete('all')
            c.create_rectangle(0, 0, 80, 30, fill=K.hexcol(k.colour(part)), outline='')
        self.v_collar.set(str(k.collar))

    def on_select(self, _e=None):
        s = self.tree.selection()
        if not s:
            return
        self.sel = int(s[0])
        self._fill_editor(self.current())
        self.redraw(rebuild=True)

    def _changed(self, msg):
        self.team.dirty = True
        keep = self.sel
        self.app.render_team()
        self.sel = keep
        self.render()
        self.app.toast(msg)

    def _need_folder(self):
        if not self.team:
            return False
        if not self.team_dir():
            messagebox.showinfo('Save the team first', 'Save this team as a .ted first, so the kit PNGs have a folder to go in.')
            return False
        return True

    # ------------------------------------------------------------ actions
    def import_one(self):
        k = self.current()
        if not k or not k.used or not self._need_folder():
            return
        f = filedialog.askopenfilename(title='Kit texture for %s' % k.label,
                                       filetypes=[('Kit texture (PNG, DDS, FTEX)', K.TEXTURE_TYPES), ('All files', '*.*')],
                                       initialdir=self.app.settings.get('kit_dir') or self.team_dir())
        if not f:
            return
        self.app.settings['kit_dir'] = os.path.dirname(f)
        if not self._check_png(f):
            return
        dst = K.import_png(self.team, k, f, self.team_dir(), self.team_label())
        self._apply_auto(k, dst, quiet=True)
        self._changed('%s ← %s (copied to the team folder, colours read from it). Save to write the .ted.' % (
            k.label, os.path.basename(f)))

    def import_many(self):
        if not self._need_folder():
            return
        fs = filedialog.askopenfilenames(title='Kit PNGs for %s' % self.team_label(),
                                         filetypes=[('Kit texture (PNG, DDS, FTEX)', K.TEXTURE_TYPES), ('All files', '*.*')],
                                         initialdir=self.app.settings.get('kit_dir') or self.team_dir())
        if not fs:
            return
        self.app.settings['kit_dir'] = os.path.dirname(fs[0])
        plan, skipped = [], []
        for f in fs:
            code = K.guess_code(f)
            if not code:
                skipped.append(os.path.basename(f))
            else:
                plan.append((code, f))
        if skipped:
            # unknown names fill the next player slots in order
            have = {c for c, _ in plan}
            n = 1
            for f in skipped:
                while 'p%d' % n in have:
                    n += 1
                plan.append(('p%d' % n, f))
                have.add('p%d' % n)
        done = []
        for code, f in sorted(plan):
            if not self._check_png(f):
                continue
            gk, idx = code[0] == 'g', int(code[1]) - 1
            slot = next((k for k in self.slots() if k.used and k.is_gk == gk and k.index == idx), None)
            if slot is None:
                slot = K.add_slot(self.team, gk)
                if slot is None:
                    messagebox.showwarning('No free slot', 'All 5 kit slots are in use; %s was not added.' % os.path.basename(f))
                    continue
                if slot.index != idx:
                    slot.uid = (slot.uid & ~0x7F) | idx
            dst = K.import_png(self.team, slot, f, self.team_dir(), self.team_label())
            self._apply_auto(slot, dst, quiet=True)
            done.append('%s ← %s' % (slot.short_code, os.path.basename(f)))
        if done:
            self._changed('Imported %d kit%s: %s. Save to write the .ted.' % (
                len(done), '' if len(done) == 1 else 's', ', '.join(done)))

    def to_converter(self):
        k = self.current()
        files = []
        if k and k.used and k.image and self.team_dir():
            p = K.find_image(self.team_dir(), k.image)
            if p:
                files.append(p)
        self.app.open_converter(files)

    def _check_png(self, f):
        try:
            w, h = K.texture_size(f)
        except Exception as e:
            messagebox.showerror('Not a kit PNG', '%s: %s' % (os.path.basename(f), e))
            return False
        if w != h or w not in (512, 1024, 2048, 4096):
            return messagebox.askyesno('Unusual size', '%s is %d×%d. PES 2021 kits are square (1024 or 2048 px). '
                                                       'Use it anyway?' % (os.path.basename(f), w, h))
        return True

    def _apply_auto(self, k, path, quiet=False):
        try:
            tex = self.texture(path)
        except Exception as e:
            if not quiet:
                messagebox.showerror('Could not read PNG', str(e))
            return False
        for part, rgb in K.kit_colours(tex).items():
            k.set_colour(part, rgb)
        return True

    def auto_colours(self):
        k = self.current()
        d = self.team_dir()
        path = K.find_image(d, k.image) if k and d else None
        if not path:
            messagebox.showinfo('No PNG', 'This kit has no PNG in the team folder.')
            return
        if self._apply_auto(k, path):
            self._changed('Kit colours read from %s.' % os.path.basename(path))

    def pick_colour(self, part):
        k = self.current()
        if not k or not k.used:
            return
        rgb, hx = colorchooser.askcolor(color=K.hexcol(k.colour(part)), title='%s colour' % dict(PART_LABELS)[part],
                                        parent=self.app)
        if rgb:
            k.set_colour(part, [int(x) for x in rgb])
            self._changed('%s colour set to %s.' % (dict(PART_LABELS)[part], hx))

    def set_collar(self):
        k = self.current()
        if not k or not k.used:
            return
        try:
            v = max(1, min(16, int(self.v_collar.get())))
        except ValueError:
            return
        if v != k.collar:
            k.collar = v
            self._changed('Collar set to model %d.' % v)

    def add_slot(self, gk):
        if not self.team:
            return
        k = K.add_slot(self.team, gk)
        if not k:
            messagebox.showinfo('No free slot', 'All 5 kit slots are in use.')
            return
        self.sel = k.slot
        self._changed('Added %s in slot %d. Import its PNG next.' % (k.label, k.slot + 1))

    def remove(self):
        k = self.current()
        if not k or not k.used:
            return
        if not messagebox.askyesno('Remove kit', 'Empty slot %d (%s)? The PNG file stays in the folder.' % (k.slot + 1, k.label)):
            return
        K.clear_slot(k)
        self.sel = None
        self._changed('Kit slot %d emptied.' % (k.slot + 1))

    # ------------------------------------------------------------ model
    def app_root(self):
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def ensure_model(self):
        if self.model or self.model_loading or self.model_err:
            return
        self.model_loading = True
        self.model_lbl.config(text='Looking for the 3D kit model…')
        root = os.path.dirname(self.app_root())
        extra = self.app.settings.get('kit_model')

        def work():
            try:
                path = K.find_model(self.app_root(), [root], extra)
                if not path:
                    raise FileNotFoundError('no model')
                m = K.Model(path)
                for n in K.outfit_parts(m):
                    m.part(n)
                res = (m, None)
            except FileNotFoundError:
                res = (None, 'none')
            except Exception as e:
                res = (None, str(e))
            self._loaded = res
        self._loaded = None
        threading.Thread(target=work, daemon=True).start()
        self._poll_model()

    def _poll_model(self):
        if self._loaded is None:
            self.app.after(60, self._poll_model)
            return
        res, self._loaded = self._loaded, None
        self._model_ready(*res)

    def _model_ready(self, m, err):
        self.model_loading = False
        self.model, self.model_err = m, err
        self.mesh = self.mesh_key = None
        self._model_text()
        self.redraw(rebuild=True)

    def _model_text(self):
        eng = 'Rust renderer' if tc._fast is not None and hasattr(tc._fast, 'render_kit') else 'Python preview'
        if self.model:
            self.model_lbl.config(text='%s · %s · drag to turn' % (
                os.path.basename(self.model.path), eng))
        elif self.model_err == 'none':
            self.model_lbl.config(text='No 3D model yet: click "3D model…" and pick your Okarin Kit Editor zip.')
        elif self.model_err:
            self.model_lbl.config(text='3D model could not be read: %s' % self.model_err)

    def choose_model(self):
        f = filedialog.askopenfilename(title='Okarin Kit Editor zip or a PES kit model (.glb)',
                                       filetypes=[('Kit editor zip or glTF model', '*.zip *.glb'), ('All files', '*.*')],
                                       initialdir=os.path.dirname(self.app_root()))
        if not f:
            return
        self.app.config(cursor='watch')
        self.app.update()
        path = K.extract_model(f, self.app_root())
        self.app.config(cursor='')
        if not path:
            messagebox.showerror('No model inside', 'No kit model (.glb) was found in %s.' % os.path.basename(f))
            return
        self.app.settings['kit_model'] = path
        self.model = None
        self.model_err = None
        self.ensure_model()

    # ------------------------------------------------------------ textures
    def texture(self, path, size=512):
        key = (os.path.normcase(path), os.path.getmtime(path), size)
        t = self.tex_cache.get(key)
        if t is None:
            t = K.load_texture(self.app, path, size)
            if len(self.tex_cache) > 12:
                self.tex_cache.clear()
            self.tex_cache[key] = t
        return t

    def kit_texture(self, k):
        d = self.team_dir()
        path = K.find_image(d, k.image) if d and k.image else None
        if path:
            try:
                return self.texture(path), path
            except Exception:
                pass
        return K.plain_texture({p: k.colour(p) for p in K.PARTS}), None

    # ------------------------------------------------------------ drawing
    def visible(self):
        try:
            return self.app.nb.select() == str(self.app.tab_kits)
        except Exception:
            return False

    def redraw(self, rebuild=False):
        if self._pending or not self.visible():
            return
        self._pending = True
        self.app.after_idle(self._draw)

    def _draw(self, fast=False):
        self._pending = False
        cv = self.cv
        w, h = max(50, cv.winfo_width()), max(50, cv.winfo_height())
        cv.delete('all')
        k = self.current()
        if not self.team or not k or not k.used:
            cv.create_text(w // 2, h // 2, text='Open a team and pick a kit', fill=self.p['SUBTLE'], font=(self.p['FONT'], 12))
            return
        tex, path = self.kit_texture(k)
        if self.v_mode.get() == '2D':
            self._draw_2d(path, w, h)
            return
        if not self.model:
            self.ensure_model()
            self._model_text()
            if self.model_loading:
                cv.create_text(w // 2, h // 2, text='Loading 3D model…', fill=self.p['MUTED'], font=(self.p['FONT'], 11))
            else:
                self._draw_2d(path, w, h)
            return
        sleeves = {'Short sleeves': 'short', 'Long sleeves': 'long', 'Goalkeeper': 'gk'}.get(
            self.sleeves.value(self.v_sleeve.get()), 'gk' if k.is_gk else 'short')
        key = (sleeves, k.collar, self.v_tight.get())
        if self.mesh is None or self.mesh_key != key:
            self.mesh = K.Mesh(self.model, K.outfit_parts(self.model, sleeves, k.collar, 'long', self.v_tight.get()))
            self.mesh_key = key
        ppm = None
        try:
            bgc = self.p['PREVIEW_BG']
            ppm = K.render(self.mesh, tex, self.yaw, self.pitch, self.zoom, w, h, ss=1 if fast else 2,
                           bg=tuple(int(bgc[i:i + 2], 16) for i in (1, 3, 5)))
        except Exception as e:
            self.app.toast('Renderer error: %s' % e)
        if ppm:
            self._photo = tk.PhotoImage(master=self.app, data=ppm, format='PPM')
            cv.create_image(0, 0, image=self._photo, anchor='nw')
        else:
            self._photo = None
            step = 2 if fast else 1
            for _d, pts, col in K.project_polys(self.mesh, tex, self.yaw, self.pitch, self.zoom, w, h, step):
                cv.create_polygon(pts, fill=col, outline=col)
        cv.create_text(12, h - 12, anchor='sw', text=k.label + ('' if path else '  ·  colours only (no PNG)'),
                       fill=self.p['MUTED'], font=(self.p['FONT'], 9))

    def _draw_2d(self, path, w, h):
        cv = self.cv
        if not path:
            cv.create_text(w // 2, h // 2, text='No PNG for this kit', fill=self.p['SUBTLE'], font=(self.p['FONT'], 12))
            return
        try:
            img = tk.PhotoImage(master=self.app, file=path)
            side = max(img.width(), img.height())
            k = max(1, math.ceil(side / max(50, min(w, h) - 20)))
            if k > 1:
                small = tk.PhotoImage(master=self.app)
                small.tk.call(small, 'copy', img, '-subsample', k, k)
                img = small
            self._photo = img
            cv.create_image(w // 2, h // 2, image=img)
        except Exception as e:
            cv.create_text(w // 2, h // 2, text='Could not show PNG: %s' % e, fill=self.p['ERR'])

    # ------------------------------------------------------------ interaction
    def set_view(self, name):
        self.yaw, self.pitch = VIEWS[name]
        self.zoom = 1.0
        self.v_mode.set('3D')
        self.redraw()

    def spin(self, step=0):
        if step >= 36 or not self.visible():
            return
        self.yaw += 2 * math.pi / 36
        self._draw(fast=step < 35)
        self.app.after(30, lambda: self.spin(step + 1))

    def _press(self, e):
        self._drag = (e.x, e.y, self.yaw, self.pitch)

    def _motion(self, e):
        if not self._drag or self.v_mode.get() != '3D':
            return
        x0, y0, yaw, pitch = self._drag
        self.yaw = yaw + (e.x - x0) * 0.012
        self.pitch = max(-0.7, min(0.7, pitch + (e.y - y0) * 0.006))
        if not self._pending:
            self._pending = True
            self.app.after(16, lambda: self._draw(fast=True))

    def _release(self, _e):
        if self._drag:
            self._drag = None
            self.redraw()

    def _zoom(self, d):
        self.zoom = max(0.6, min(3.5, self.zoom * (1.12 if d > 0 else 1 / 1.12)))
        self.redraw()

    def save_image(self):
        if not self._photo:
            messagebox.showinfo('Save image', 'Saving a picture needs the Rust renderer or the 2D view.')
            return
        k = self.current()
        name = '%s %s preview.png' % (self.team_label(), k.short_code if k else 'kit')
        f = filedialog.asksaveasfilename(title='Save preview image', defaultextension='.png',
                                         initialfile=name, filetypes=[('PNG image', '*.png')],
                                         initialdir=self.team_dir())
        if f:
            try:
                self._photo.write(f, format='png')
                self.app.toast('Saved %s' % os.path.basename(f))
            except Exception as e:
                messagebox.showerror('Could not save', str(e))
