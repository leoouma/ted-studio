"""Texture converter window: PNG / DDS / FTEX in any direction, in batches."""
import os
import queue
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import ttk, filedialog, messagebox

from . import texconv as TX
from . import tooltips as TT

ALPHA = [('keep', 'Keep as is'), ('opaque', 'Make opaque'), ('mask', 'Use PNG mask')]
FTYPES = [('auto', 'Auto (Normal for _nrm files)'), ('diffuse', 'Diffuse'), ('material', 'Material'),
          ('normal', 'Normal'), ('cube', 'Cube')]
OPS = [('auto', 'Auto (by file type)')] + [(o, TX.OP_LABEL[o]) for o in TX.OPS]


def _tr(s):
    from . import i18n
    return i18n._(s)


class ConverterWindow(tk.Toplevel):
    """One per app; ConverterWindow.open(app, files) reuses it."""
    _inst = None

    @classmethod
    def open(cls, app, files=()):
        w = cls._inst
        if w is None or not w.winfo_exists():
            w = cls(app)
            cls._inst = w
        else:
            w.deiconify()
            w.lift()
        if files:
            w.add(files)
        return w

    def __init__(self, app):
        from . import app as A
        super().__init__(app)
        self.A, self.app = A, app
        self.title('Texture converter')
        self.configure(bg=A.BG)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry('%dx%d+30+20' % (min(1120, sw - 60), min(720, sh - 90)))
        self.minsize(900, 560)
        self.transient(app)
        self.items = []          # dicts: path, op, status, detail
        self.q = queue.Queue()
        self.busy = False
        self.log_lines = []
        self._photo = None
        s = dict(app.settings.get('texconv') or {})
        self.v_op = tk.StringVar(value=s.get('op', 'auto'))
        self.v_fmt = tk.StringVar(value=s.get('fmt', 'bc3'))
        self.v_mips = tk.BooleanVar(value=s.get('mips', True))
        self.v_fast = tk.BooleanVar(value=s.get('fast', False))
        self.v_alpha = tk.StringVar(value=s.get('alpha', 'keep'))
        self.v_mask = tk.StringVar(value=s.get('mask', ''))
        self.v_type = tk.StringVar(value=s.get('ftex_type', 'auto'))
        self.v_keep = tk.BooleanVar(value=s.get('keep_dds', False))
        self.v_out = tk.StringVar(value=s.get('output', ''))
        self._build()
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.after(120, self._poll)

    # ------------------------------------------------------------ layout
    def _combo(self, parent, var, pairs, width=30):
        """A read-only combobox showing labels while the variable keeps codes."""
        labels = [_tr(l) for _, l in pairs]
        codes = [c for c, _ in pairs]
        shown = tk.StringVar(value=labels[codes.index(var.get())] if var.get() in codes else labels[0])
        if var.get() not in codes:
            var.set(codes[0])
        cb = ttk.Combobox(parent, textvariable=shown, values=labels, state='readonly', width=width)
        cb.bind('<<ComboboxSelected>>', lambda e: (var.set(codes[labels.index(shown.get())]), self._sync()))
        return cb

    def _build(self):
        A = self.A
        outer, w = A.card(self)
        outer.pack(fill='both', expand=True, padx=14, pady=14)
        hdr = ttk.Frame(w, style='Card.TFrame')
        hdr.pack(fill='x', padx=18, pady=(14, 4))
        ttk.Label(hdr, text='Texture converter', style='H2.TLabel').pack(anchor='w')
        ttk.Label(hdr, text='Convert kits, badges and other PES textures between PNG, DDS and FTEX. '
                            'Add files, check the settings on the right and press Convert.',
                  style='Muted.TLabel', wraplength=1000).pack(anchor='w')
        body = ttk.Frame(w, style='Card.TFrame')
        body.pack(fill='both', expand=True, padx=18, pady=(8, 14))

        # ---- files
        left = ttk.Frame(body, style='Card.TFrame')
        left.pack(side='left', fill='both', expand=True)
        bar = ttk.Frame(left, style='Card.TFrame')
        bar.pack(fill='x')
        ttk.Button(bar, text='Add files…', style='Accent.TButton', command=self.add_files).pack(side='left')
        ttk.Button(bar, text='Add folder…', command=self.add_folder).pack(side='left', padx=(8, 0))
        ttk.Button(bar, text='Remove', command=self.remove_sel).pack(side='left', padx=(8, 0))
        ttk.Button(bar, text='Clear all', command=self.clear).pack(side='left', padx=(8, 0))
        self.count_lbl = ttk.Label(bar, text='', style='Muted.TLabel')
        self.count_lbl.pack(side='right')
        tf = ttk.Frame(left, style='Card.TFrame')
        tf.pack(fill='both', expand=True, pady=(8, 0))
        self.tree = ttk.Treeview(tf, columns=('op', 'info', 'status'), show='tree headings', selectmode='extended')
        self.tree.heading('#0', text='File')
        self.tree.heading('op', text='Conversion')
        self.tree.heading('info', text='Details')
        self.tree.heading('status', text='Status')
        self.tree.column('#0', width=230)
        self.tree.column('op', width=150, stretch=False)
        self.tree.column('info', width=200)
        self.tree.column('status', width=120, stretch=False)
        sb = ttk.Scrollbar(tf, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        self.tree.tag_configure('ok', foreground=A.OK)
        self.tree.tag_configure('err', foreground=A.ERR)
        self.tree.bind('<<TreeviewSelect>>', lambda e: self.show_preview())
        self.tree.bind('<Delete>', lambda e: self.remove_sel())
        TT.tip(self.tree, 'Files waiting to be converted. Select one to preview it; Delete removes it from the list.')
        pv = ttk.Frame(left, style='Card.TFrame')
        pv.pack(fill='x', pady=(10, 0))
        holder = tk.Frame(pv, bg=A.BORDER)
        holder.pack(side='left')
        self.pv = tk.Canvas(holder, width=200, height=200, bg=A.PREVIEW_BG, highlightthickness=0)
        self.pv.pack(padx=1, pady=1)
        self.pv_info = ttk.Label(pv, text='Select a file to preview it.', style='Muted.TLabel', wraplength=420,
                                 justify='left')
        self.pv_info.pack(side='left', anchor='n', padx=14)

        # ---- settings
        tk.Frame(body, bg=A.BORDER, width=1).pack(side='left', fill='y', padx=16)
        right = ttk.Frame(body, style='Card.TFrame', width=330)
        right.pack(side='left', fill='y')
        ttk.Label(right, text='SETTINGS', style='Cap.TLabel').pack(anchor='w')
        g = ttk.Frame(right, style='Card.TFrame')
        g.pack(fill='x', pady=(4, 0))
        r = 0

        def row(label, widget, tip):
            nonlocal r
            ttk.Label(g, text=label, style='Muted.TLabel').grid(row=r, column=0, sticky='w', pady=(6, 0))
            widget.grid(row=r + 1, column=0, columnspan=2, sticky='ew')
            TT.tip(widget, tip)
            r += 2
        row('Operation', self._combo(g, self.v_op, OPS),
            'What to convert. Auto turns pictures and DDS into FTEX and FTEX into PNG.')
        self.cb_fmt = self._combo(g, self.v_fmt, [(c, l) for l, c in TX.DDS_FORMATS])
        row('DDS format', self.cb_fmt, 'Compression for new DDS and FTEX files. DXT5 / BC3 keeps transparency and '
                                       'suits kits and badges; DXT1 / BC1 is half the size but has no transparency.')
        self.cb_type = self._combo(g, self.v_type, FTYPES)
        row('FTEX type', self.cb_type, 'Texture type for PES / Fox Engine: Diffuse, Material, Normal or Cube.')
        self.cb_alpha = self._combo(g, self.v_alpha, ALPHA)
        row('Alpha', self.cb_alpha, 'Transparency of the result: keep it, make the picture fully opaque, '
                                    'or take it from a separate PNG mask.')
        mf = ttk.Frame(g, style='Card.TFrame')
        self.e_mask = ttk.Entry(mf, textvariable=self.v_mask)
        self.e_mask.pack(side='left', fill='x', expand=True)
        self.b_mask = ttk.Button(mf, text='…', width=3, command=self.pick_mask)
        self.b_mask.pack(side='left', padx=(6, 0))
        row('Alpha mask', mf, 'PNG whose transparency (or brightness) becomes the alpha of every converted picture.')
        ch = ttk.Frame(g, style='Card.TFrame')
        self.c_mips = ttk.Checkbutton(ch, text='Generate mipmaps', variable=self.v_mips)
        self.c_mips.pack(anchor='w')
        TT.tip(self.c_mips, 'Adds the smaller copies the game uses at a distance. Leave on for kits and badges.')
        self.c_fast = ttk.Checkbutton(ch, text='Fast compression', variable=self.v_fast)
        self.c_fast.pack(anchor='w')
        TT.tip(self.c_fast, 'Compresses DDS faster, with a possible small quality loss.')
        self.c_keep = ttk.Checkbutton(ch, text='Also save the DDS (when making FTEX)', variable=self.v_keep)
        self.c_keep.pack(anchor='w')
        TT.tip(self.c_keep, 'Keeps the intermediate DDS next to the FTEX.')
        ch.grid(row=r, column=0, columnspan=2, sticky='w', pady=(10, 0))
        r += 1
        of = ttk.Frame(g, style='Card.TFrame')
        ttk.Entry(of, textvariable=self.v_out).pack(side='left', fill='x', expand=True)
        ttk.Button(of, text='…', width=3, command=self.pick_out).pack(side='left', padx=(6, 0))
        row('Output folder (empty = next to each file)', of, 'Where converted files go. Leave empty to write each '
                                                              'file next to the original.')
        g.columnconfigure(0, weight=1)
        self.convert_btn = ttk.Button(right, text='Convert', style='Accent.TButton', command=self.convert)
        self.convert_btn.pack(fill='x', pady=(16, 6))
        TT.tip(self.convert_btn, 'Convert every file in the list with these settings.')
        self.pb = ttk.Progressbar(right, mode='determinate')
        self.pb.pack(fill='x')
        self.status = ttk.Label(right, text='Add PNG, DDS or FTEX files to convert.', style='Muted.TLabel',
                                wraplength=290, justify='left')
        self.status.pack(anchor='w', pady=(6, 0))
        bb = ttk.Frame(right, style='Card.TFrame')
        bb.pack(fill='x', pady=(8, 0))
        ttk.Button(bb, text='Log', command=self.show_log).pack(side='left')
        ttk.Button(bb, text='Open output folder', command=self.open_out).pack(side='left', padx=(8, 0))
        eng = 'Rust engine' if TX.NATIVE else 'Python engine (slower; JPEG and BC7 need the Rust module)'
        ttk.Label(right, text=eng, style='Muted.TLabel', wraplength=320).pack(anchor='w', pady=(10, 0))
        self._sync()

    # ------------------------------------------------------------ settings
    def _sync(self):
        op = self.v_op.get()
        makes = op in ('auto', 'png_ftex', 'img_dds')
        state = 'readonly' if makes else 'disabled'
        self.cb_fmt.configure(state=state)
        self.cb_alpha.configure(state=state)
        self.cb_type.configure(state='readonly' if op in ('auto', 'png_ftex', 'dds_ftex') else 'disabled')
        mask = makes and self.v_alpha.get() == 'mask'
        self.e_mask.configure(state='normal' if mask else 'disabled')
        self.b_mask.configure(state='normal' if mask else 'disabled')
        for c in (self.c_mips, self.c_fast):
            c.configure(state='normal' if makes else 'disabled')
        self.c_keep.configure(state='normal' if op in ('auto', 'png_ftex') else 'disabled')
        for it in self.items:
            self._show_row(it)

    def _save(self):
        self.app.settings['texconv'] = dict(op=self.v_op.get(), fmt=self.v_fmt.get(), mips=self.v_mips.get(),
                                            fast=self.v_fast.get(), alpha=self.v_alpha.get(), mask=self.v_mask.get(),
                                            ftex_type=self.v_type.get(), keep_dds=self.v_keep.get(),
                                            output=self.v_out.get().strip())
        from . import app as A
        A.save_settings(self.app.settings)

    def options(self):
        op = self.v_op.get()
        return TX.Options(None if op == 'auto' else op, self.v_fmt.get(), self.v_mips.get(), self.v_fast.get(),
                          self.v_alpha.get(), self.v_mask.get().strip(), self.v_type.get(), self.v_keep.get(),
                          self.v_out.get().strip())

    def pick_mask(self):
        f = filedialog.askopenfilename(parent=self, title='Choose a PNG alpha mask.',
                                       filetypes=[('PNG alpha mask', '*.png'), ('All files', '*.*')])
        if f:
            self.v_mask.set(f)

    def pick_out(self):
        d = filedialog.askdirectory(parent=self, title='Output folder', initialdir=self.v_out.get() or None)
        if d:
            self.v_out.set(d)

    # ------------------------------------------------------------ queue
    def add_files(self):
        fs = filedialog.askopenfilenames(
            parent=self, title='Choose textures',
            filetypes=[('Textures', '*.png *.jpg *.jpeg *.bmp *.tga *.dds *.ftex'), ('All files', '*.*')],
            initialdir=self.app.settings.get('tex_dir') or None)
        if fs:
            self.app.settings['tex_dir'] = os.path.dirname(fs[0])
            self.add(fs)

    def add_folder(self):
        d = filedialog.askdirectory(parent=self, title='Folder with textures',
                                    initialdir=self.app.settings.get('tex_dir') or None)
        if not d:
            return
        self.app.settings['tex_dir'] = d
        fs = [os.path.join(d, f) for f in sorted(os.listdir(d))
              if os.path.splitext(f)[1].lower() in TX.IMAGE_EXT + ('.dds', '.ftex')]
        if not fs:
            messagebox.showinfo('No textures', 'That folder has no PNG, DDS or FTEX files.', parent=self)
            return
        self.add(fs)

    def add(self, files):
        have = {os.path.normcase(i['path']) for i in self.items}
        for f in files:
            if os.path.normcase(f) in have or not os.path.isfile(f):
                continue
            it = {'path': f, 'status': 'Ready', 'iid': None, 'detail': ''}
            it['iid'] = self.tree.insert('', 'end', text=os.path.basename(f))
            self.items.append(it)
            self._show_row(it)
            have.add(os.path.normcase(f))
        self._count()
        if self.items and not self.tree.selection():
            self.tree.selection_set(self.items[-1]['iid'])
        self._set_status(_tr('{0} file(s) ready to convert.').format(len(self.items)))

    def _op_for(self, path):
        op = self.v_op.get()
        return TX.auto_op(path) if op == 'auto' else op

    def _show_row(self, it):
        op = self._op_for(it['path'])
        tag = 'ok' if it['status'] == 'Done' else 'err' if it['status'] == 'Failed' else ''
        info = it.get('info')
        if info is None:
            info = it['info'] = TX.describe(it['path'])
        self.tree.item(it['iid'], values=(TX.OP_LABEL.get(op, '—'), info, _tr(it['status'])), tags=(tag,))

    def _count(self):
        self.count_lbl.configure(text=_tr('{0} files').format(len(self.items)) if self.items else '')

    def remove_sel(self):
        sel = set(self.tree.selection())
        if not sel or self.busy:
            return
        for it in [i for i in self.items if i['iid'] in sel]:
            self.tree.delete(it['iid'])
            self.items.remove(it)
        self._count()

    def clear(self):
        if self.busy:
            return
        self.tree.delete(*self.tree.get_children())
        self.items = []
        self._count()
        self.pv.delete('all')
        self.pv_info.configure(text=_tr('Select a file to preview it.'))

    # ------------------------------------------------------------ preview
    def show_preview(self):
        sel = self.tree.selection()
        if not sel:
            return
        it = next((i for i in self.items if i['iid'] == sel[0]), None)
        if not it:
            return
        path = it['path']
        self.pv.delete('all')
        self.pv.create_text(100, 100, text=_tr('Loading…'), fill=self.A.MUTED)
        lines = [os.path.basename(path), it.get('info') or '']
        if it.get('detail'):
            lines.append(it['detail'])

        def work():
            try:
                img = TX.preview(path, 200)
                data = TX.png_bytes(_checker(img))
                self.q.put(('preview', path, data, lines))
            except Exception as e:
                self.q.put(('preview', path, None, lines + [str(e)]))
        threading.Thread(target=work, daemon=True).start()

    def _put_preview(self, path, data, lines):
        sel = self.tree.selection()
        cur = next((i['path'] for i in self.items if sel and i['iid'] == sel[0]), None)
        if cur != path:
            return
        self.pv.delete('all')
        if data:
            import base64
            self._photo = tk.PhotoImage(master=self, data=base64.b64encode(data).decode('ascii'))
            self.pv.create_image(100, 100, image=self._photo)
        self.pv_info.configure(text='\n'.join(l for l in lines if l))

    # ------------------------------------------------------------ convert
    def convert(self):
        if self.busy:
            return
        if not self.items:
            messagebox.showinfo('Nothing to convert', 'Add PNG/DDS/FTEX files to convert.', parent=self)
            return
        opts = self.options()
        if opts.alpha == 'mask' and (opts.op in (None, 'png_ftex', 'img_dds')) and not os.path.isfile(opts.alpha_mask):
            messagebox.showwarning('Alpha mask', 'Choose a PNG alpha mask.', parent=self)
            return
        self._save()
        jobs = [it for it in self.items]
        for it in jobs:
            it['status'] = 'Waiting'
            it['detail'] = ''
            self._show_row(it)
        self.busy = True
        self.convert_btn.configure(state='disabled', text=_tr('Converting…'))
        self.pb.configure(maximum=len(jobs), value=0)
        self.log_lines.append('[%s] START  %s · %d file(s) · %s' % (
            time.strftime('%H:%M:%S'), TX.OP_LABEL.get(opts.op, 'Auto'), len(jobs), opts.output or 'next to each file'))
        workers = min(4, os.cpu_count() or 1) if TX.NATIVE else 1

        def run():
            def one(it):
                t0 = time.time()
                self.q.put(('state', it, 'Converting'))
                try:
                    out = TX.convert(it['path'], opts)
                    self.q.put(('done', it, out, time.time() - t0))
                except Exception as e:
                    self.q.put(('fail', it, str(e) or e.__class__.__name__, time.time() - t0))
            with ThreadPoolExecutor(max_workers=workers) as ex:
                list(ex.map(one, jobs))
            self.q.put(('finished',))
        threading.Thread(target=run, daemon=True).start()

    def _poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                kind = m[0]
                if kind == 'preview':
                    self._put_preview(*m[1:])
                elif kind == 'state':
                    m[1]['status'] = m[2]
                    self._show_row(m[1])
                elif kind == 'done':
                    it, out, dt = m[1:]
                    it['status'] = 'Done'
                    it['detail'] = '→ ' + ', '.join(os.path.basename(p) for p in out)
                    self._show_row(it)
                    self.pb.step(1)
                    self.log_lines.append('[%s] OK    %s → %s (%d ms)' % (
                        time.strftime('%H:%M:%S'), os.path.basename(it['path']), ', '.join(out), dt * 1000))
                elif kind == 'fail':
                    it, err, dt = m[1:]
                    it['status'] = 'Failed'
                    it['detail'] = err
                    self._show_row(it)
                    self.pb.step(1)
                    self.log_lines.append('[%s] FAIL  %s: %s' % (time.strftime('%H:%M:%S'), it['path'], err))
                elif kind == 'finished':
                    self._finished()
        except queue.Empty:
            pass
        if self.winfo_exists():
            self.after(120, self._poll)

    def _finished(self):
        self.busy = False
        self.convert_btn.configure(state='normal', text=_tr('Convert'))
        ok = sum(1 for i in self.items if i['status'] == 'Done')
        bad = sum(1 for i in self.items if i['status'] == 'Failed')
        where = self.v_out.get().strip() or _tr('the same folders')
        if bad:
            msg = _tr('Done: {0} converted to {1}, errors: {2}.').format(ok, where, bad)
        else:
            msg = _tr('Done: {0} converted to {1}.').format(ok, where)
        self._set_status(msg)
        self.log_lines.append('[%s] Finished: %d ok, %d failed' % (time.strftime('%H:%M:%S'), ok, bad))
        self.show_preview()
        self.app.toast(msg)

    def _set_status(self, text):
        self.status.configure(text=text)

    def show_log(self):
        A = self.A
        w = tk.Toplevel(self)
        w.title(_tr('Conversion log'))
        w.configure(bg=A.CARD)
        w.geometry('760x420')
        txt = tk.Text(w, bg=A.CODE_BG, fg=A.CODE_FG, font=('Consolas', 10), relief='flat', padx=10, pady=8,
                      insertbackground=A.CODE_FG)
        txt.pack(fill='both', expand=True)
        txt.insert('1.0', '\n'.join(self.log_lines) or _tr('No conversion log yet.'))
        txt.configure(state='disabled')
        b = ttk.Frame(w, style='Card.TFrame')
        b.pack(fill='x', pady=6, padx=8)

        def copy():
            w.clipboard_clear()
            w.clipboard_append('\n'.join(self.log_lines))
        ttk.Button(b, text='Copy', command=copy).pack(side='left')
        ttk.Button(b, text='Close', command=w.destroy).pack(side='right')

    def open_out(self):
        d = self.v_out.get().strip()
        if not d:
            sel = self.tree.selection()
            it = next((i for i in self.items if sel and i['iid'] == sel[0]), None) or (self.items[0] if self.items else None)
            d = os.path.dirname(it['path']) if it else ''
        if d and os.path.isdir(d):
            try:
                if hasattr(os, 'startfile'):
                    os.startfile(d)
                else:
                    import subprocess
                    subprocess.Popen(['xdg-open', d])
            except Exception as e:
                messagebox.showerror('Could not open the folder', str(e), parent=self)

    def close(self):
        if self.busy and not messagebox.askyesno('Converting', 'Files are still being converted. Close anyway?',
                                                 parent=self):
            return
        self._save()
        ConverterWindow._inst = None
        self.destroy()


def _checker(img):
    """Put a transparent picture on a light checkerboard so its alpha is visible."""
    if not img.has_alpha():
        return img
    w, h, s = img.w, img.h, img.rgba
    out = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            o = (y * w + x) * 4
            a = s[o + 3]
            bg = 238 if ((x >> 3) + (y >> 3)) & 1 else 210
            for c in range(3):
                out[o + c] = (s[o + c] * a + bg * (255 - a)) // 255
            out[o + 3] = 255
    return TX.Image(w, h, out)
