"""Kits: the .ted uniform slots, PNG kit textures and the 3D kit model.

A PES 2021 .ted holds 5 uniform slots of 132 bytes at offset 1668. Each slot
names a PNG kit texture (imageFileName) that sits next to the .ted, plus the
shirt / shorts / socks colours (6-bit RGB) and the collar model.

uniformId = teamId << 14 | kit index, with 0x80 set for goalkeeper kits
(seen in every 2021 KPL file: p1 = ...000, p2 = ...001, g1 = ...080).

The 3D preview uses a glTF kit model whose UVs follow the PES 2021 kit
texture layout (the same layout Okarin Kit Editor uses). The model is not
shipped with TED Studio: it is read from the user's own Okarin Kit Editor
download (zip or folder) or any .glb the user picks, and cached in
TedStudio/models/.
"""
import json
import sys
import os
import shutil
import struct
import zipfile
from array import array

from . import tedcore as tc

UNI, ULEN, NSLOTS = tc.UNI, 132, 5
GK_FLAG = 0x80

# (byte, bit, bits) inside a uniform slot (TEditor PES 2021 map)
F = {
    'uniformId': (0, 0, 32),
    'isImageSet': (31, 7, 1),
    'collar': (76, 6, 4),          # stored value + 1 = collar model
    'shirtR': (23, 0, 6), 'shirtG': (89, 0, 6), 'shirtB': (89, 6, 6),
    'shortR': (32, 6, 6), 'shortG': (33, 4, 6), 'shortB': (34, 2, 6),
    'sockR': (41, 4, 6), 'sockG': (42, 2, 6), 'sockB': (43, 0, 6),
}
IMG, IMG_LEN = 98, 32

PARTS = ('shirt', 'short', 'sock')


def c6to8(v):
    return min(255, round(v * 255 / 63))


def c8to6(v):
    return max(0, min(63, round(v * 63 / 255)))


def hexcol(rgb):
    return '#%02x%02x%02x' % tuple(rgb)


class Kit:
    """One uniform slot of a team."""

    def __init__(self, buf, slot):
        self.buf, self.slot, self.off = buf, slot, UNI + ULEN * slot

    def _g(self, k):
        b, bit, n = F[k]
        return tc.rbits(self.buf, self.off + b, bit, n)

    def _p(self, k, v):
        b, bit, n = F[k]
        tc.wbits(self.buf, self.off + b, bit, n, int(v))

    @property
    def uid(self):
        return self._g('uniformId')

    @uid.setter
    def uid(self, v):
        self._p('uniformId', v)

    @property
    def used(self):
        return self.uid != 0

    @property
    def is_gk(self):
        return bool(self.uid & GK_FLAG)

    @property
    def index(self):
        return self.uid & 0x7F

    @property
    def label(self):
        if not self.used:
            return 'Empty slot'
        n = self.index + 1
        if self.is_gk:
            return 'Goalkeeper %d' % n
        return {1: 'Home (1st)', 2: 'Away (2nd)', 3: 'Third'}.get(n, 'Player kit %d' % n)

    @property
    def short_code(self):
        return ('g' if self.is_gk else 'p') + str(self.index + 1)

    @property
    def image(self):
        return tc.rstr(self.buf, self.off + IMG, IMG_LEN)

    @image.setter
    def image(self, name):
        tc.wstr(self.buf, self.off + IMG, IMG_LEN, name)
        self._p('isImageSet', 1 if name else 0)

    @property
    def collar(self):
        return self._g('collar') + 1

    @collar.setter
    def collar(self, v):
        self._p('collar', max(1, min(16, int(v))) - 1)

    def colour(self, part):
        return tuple(c6to8(self._g(part + c)) for c in 'RGB')

    def set_colour(self, part, rgb):
        for c, v in zip('RGB', rgb):
            self._p(part + c, c8to6(v))


def kits(ted):
    return [Kit(ted.u, i) for i in range(NSLOTS)]


def team_id(ted):
    return tc.rbits(ted.u, tc.TEAM, 0, 32)


def add_slot(ted, gk=False):
    """Fill the first empty slot with a new kit; returns it or None."""
    ks = kits(ted)
    free = [k for k in ks if not k.used]
    if not free:
        return None
    used = {k.uid for k in ks if k.used}
    base = None
    for k in ks:
        if k.used:
            base = k.uid & ~0x3FFF
            break
    if base is None:
        base = (team_id(ted) << 14) & 0xFFFFFFFF
    flag = GK_FLAG if gk else 0
    n = 0
    while (base | flag | n) in used:
        n += 1
    k = free[0]
    # start from a copy of a kit of the same kind (fonts, number placement...)
    same = [x for x in ks if x.used and x.is_gk == gk] or [x for x in ks if x.used]
    if same:
        src = same[0]
        k.buf[k.off:k.off + ULEN] = bytes(src.buf[src.off:src.off + ULEN])
        k.image = ''
    else:
        k.collar = 1
    k.uid = base | flag | n
    return k


def clear_slot(kit):
    kit.buf[kit.off:kit.off + ULEN] = bytes(ULEN)


# ---------------------------------------------------------------- naming

def guess_code(filename):
    """Guess a kit code (p1, p2, p3, g1, g2) from a PNG file name."""
    import re
    s = os.path.splitext(os.path.basename(filename))[0].lower()
    m = re.search(r'(?:^|[\s_\-])([pg])\s?([1-9])(?:\D|$)', s)
    if m:
        return m.group(1) + m.group(2)
    gk = any(w in s for w in ('gk', 'goalkeeper', 'keeper', 'goalie'))
    if gk:
        m = re.search(r'([1-9])', s)
        return 'g' + (m.group(1) if m else '1')
    for words, code in ((('home', '1st', 'first'), 'p1'), (('away', '2nd', 'second'), 'p2'),
                        (('third', '3rd'), 'p3'), (('fourth', '4th'), 'p4')):
        if any(w in s for w in words):
            return code
    return None


def standard_name(team_name, code):
    return '%s %s.png' % (team_name.strip(), code)


def import_png(ted, kit, src, team_dir, team_name):
    """Copy a kit PNG next to the .ted and point the slot at it."""
    name = standard_name(team_name, kit.short_code)
    if len(name.encode('utf8')) >= IMG_LEN:
        name = 'kit %s.png' % kit.short_code
    dst = os.path.join(team_dir, name)
    if os.path.splitext(src)[1].lower() != '.png':
        to_png(src, dst)          # DDS, FTEX, JPG, BMP or TGA: convert on the way in
    elif os.path.abspath(src) != os.path.abspath(dst):
        shutil.copyfile(src, dst)
    kit.image = name
    return dst


TEXTURE_TYPES = '*.png *.dds *.ftex *.jpg *.jpeg *.bmp *.tga'


def texture_size(path):
    """(width, height) of a PNG, DDS or FTEX without decoding it."""
    from . import texconv as TX
    ext = os.path.splitext(path)[1].lower()
    if ext == '.dds':
        t = TX.read_dds(path)
        return t.w, t.h
    if ext == '.ftex':
        t = TX.read_ftex(path)[1]
        return t.w, t.h
    if ext == '.png':
        with open(path, 'rb') as fh:
            head = fh.read(24)
        if head[:8] != b'\x89PNG\r\n\x1a\n':
            raise ValueError('not a PNG file')
        return int.from_bytes(head[16:20], 'big'), int.from_bytes(head[20:24], 'big')
    img = TX.load_image(path)
    return img.w, img.h


def to_png(src, dst):
    """Write any texture the converter reads (DDS, FTEX, JPG, BMP, TGA, PNG) as a PNG."""
    from . import texconv as TX
    ext = os.path.splitext(src)[1].lower()
    if ext == '.dds':
        img = TX.decode_texture(TX.read_dds(src))
    elif ext == '.ftex':
        img = TX.decode_texture(TX.read_ftex(src)[1])
    else:
        img = TX.load_image(src)
    TX.save_png(img, dst)
    return dst


def find_image(team_dir, name):
    """Find a kit PNG in the team folder (Windows ignores case; we do too)."""
    if not name:
        return None
    p = os.path.join(team_dir, name)
    if os.path.isfile(p):
        return p
    try:
        low = name.lower()
        for f in os.listdir(team_dir):
            if f.lower() == low:
                return os.path.join(team_dir, f)
    except OSError:
        pass
    return None


# ---------------------------------------------------------------- textures

class Texture:
    """RGB texture, row-major, UV (0,0) top-left."""

    def __init__(self, w, h, rgb):
        self.w, self.h, self.rgb = w, h, bytes(rgb)

    def px(self, x, y):
        i = (min(self.h - 1, max(0, y)) * self.w + min(self.w - 1, max(0, x))) * 3
        return self.rgb[i], self.rgb[i + 1], self.rgb[i + 2]

    def sample(self, u, v):
        return self.px(int((u % 1.0) * self.w), int((v % 1.0) * self.h))

    def region_colour(self, x0, y0, x1, y1):
        """Most common colour (coarsely bucketed) in a UV rectangle."""
        counts, sums = {}, {}
        sx = max(1, int((x1 - x0) * self.w / 40))
        sy = max(1, int((y1 - y0) * self.h / 40))
        for y in range(int(y0 * self.h), int(y1 * self.h), sy):
            for x in range(int(x0 * self.w), int(x1 * self.w), sx):
                r, g, b = self.px(x, y)
                k = (r >> 5, g >> 5, b >> 5)
                counts[k] = counts.get(k, 0) + 1
                s = sums.setdefault(k, [0, 0, 0])
                s[0] += r
                s[1] += g
                s[2] += b
        if not counts:
            return (128, 128, 128)
        k = max(counts, key=counts.get)
        n = counts[k]
        return tuple(round(c / n) for c in sums[k])


# UV boxes of plain fabric in the PES 2021 kit layout (fractions of the
# texture): below the sponsor on the shirt front, upper shorts, sock tops.
REGIONS = {
    'shirt': (0.36, 0.70, 0.64, 0.88),
    'short': (0.03, 0.64, 0.26, 0.76),
    'sock': (0.02, 0.33, 0.16, 0.40),
}


def kit_colours(tex):
    return {p: tex.region_colour(*REGIONS[p]) for p in PARTS}


def load_texture(tkroot, path, size=512):
    """Decode a PNG with Tk (no extra packages) and scale it to ~size px."""
    import tkinter as tk
    img = tk.PhotoImage(master=tkroot, file=path)
    w, h = img.width(), img.height()
    k = max(1, max(w, h) // size)
    if k > 1:
        small = tk.PhotoImage(master=tkroot)
        small.tk.call(small, 'copy', img, '-subsample', k, k)
        img = small
    w, h = img.width(), img.height()
    try:
        data = tkroot.tk.call(img, 'data', '-format', 'ppm')
        if isinstance(data, str):
            data = data.encode('latin-1')
        return Texture(*_parse_ppm(data))
    except Exception:
        rgb = bytearray(w * h * 3)
        for y in range(h):
            for x in range(w):
                r, g, b = img.get(x, y)[:3]
                i = (y * w + x) * 3
                rgb[i:i + 3] = bytes((r, g, b))
        return Texture(w, h, rgb)


def _parse_ppm(data):
    parts, pos = [], 0
    while len(parts) < 4:
        while data[pos:pos + 1].isspace():
            pos += 1
        if data[pos:pos + 1] == b'#':
            pos = data.index(b'\n', pos) + 1
            continue
        end = pos
        while not data[end:end + 1].isspace():
            end += 1
        parts.append(data[pos:end])
        pos = end
    pos += 1
    if parts[0] != b'P6':
        raise ValueError('not a P6 image')
    w, h = int(parts[1]), int(parts[2])
    return w, h, data[pos:pos + w * h * 3]


def plain_texture(colours, size=64):
    """A flat texture painted with the slot colours (no PNG set)."""
    rgb = bytearray(size * size * 3)
    sh, so, sk = colours['shirt'], colours['short'], colours['sock']
    for y in range(size):
        for x in range(size):
            u, v = (x + 0.5) / size, (y + 0.5) / size
            if v > 0.55 and (u < 0.32 or u > 0.68):
                c = so
            elif 0.30 < v < 0.56 and (u < 0.19 or u > 0.81):
                c = sk
            else:
                c = sh
            i = (y * size + x) * 3
            rgb[i:i + 3] = bytes(c)
    return Texture(size, size, rgb)


# ---------------------------------------------------------------- 3D model

MODEL_NAME = 'pes_kit.glb'
_ZIP_MEMBER = 'resources/server/public/model/pes_kit.glb'


def models_dir(app_root):
    return os.path.join(app_root, 'models')


def find_model(app_root, search_dirs=(), extra=None):
    """Return a path to a kit .glb, extracting it from an Okarin zip if needed."""
    cands = []
    if extra:
        cands.append(extra)
    md = models_dir(app_root)
    cands.append(os.path.join(md, MODEL_NAME))
    if os.path.isdir(md):
        cands += [os.path.join(md, f) for f in sorted(os.listdir(md)) if f.lower().endswith('.glb')]
    for p in cands:
        if p and os.path.isfile(p) and p.lower().endswith('.glb'):
            return p
    home = os.path.expanduser('~')
    dirs = list(search_dirs) + [os.path.dirname(app_root), os.path.join(home, 'Downloads'),
                                os.path.join(home, 'Desktop')]
    seen = set()
    for d in dirs:
        if not d or d in seen or not os.path.isdir(d):
            continue
        seen.add(d)
        try:
            entries = os.listdir(d)
        except OSError:
            continue
        for f in sorted(entries):
            p = os.path.join(d, f)
            if 'okarin' not in f.lower():
                continue
            if f.lower().endswith('.zip'):
                got = extract_model(p, app_root)
                if got:
                    return got
            elif os.path.isdir(p):
                for root, _dirs, files in os.walk(p):
                    if MODEL_NAME in files:
                        return os.path.join(root, MODEL_NAME)
    return None


def extract_model(src, app_root):
    """Copy the kit model out of an Okarin Kit Editor zip (or a .glb)."""
    md = models_dir(app_root)
    dst = os.path.join(md, MODEL_NAME)
    if src.lower().endswith('.glb'):
        os.makedirs(md, exist_ok=True)
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copyfile(src, dst)
        return dst
    try:
        with zipfile.ZipFile(src) as z:
            names = [n for n in z.namelist() if n.replace('\\', '/').endswith(_ZIP_MEMBER)]
            if not names:
                names = [n for n in z.namelist() if n.lower().endswith('.glb')]
            if not names:
                return None
            os.makedirs(md, exist_ok=True)
            with z.open(names[0]) as fi, open(dst + '.tmp', 'wb') as fo:
                shutil.copyfileobj(fi, fo)
            os.replace(dst + '.tmp', dst)
            return dst
    except (OSError, zipfile.BadZipFile):
        return None


class Model:
    """Meshes of a glTF binary (.glb) kit model, by name."""

    def __init__(self, path):
        self.path = path
        data = open(path, 'rb').read()
        if data[:4] != b'glTF':
            raise ValueError('not a .glb file')
        jl = struct.unpack_from('<I', data, 12)[0]
        self.j = json.loads(data[20:20 + jl])
        off = 20 + jl
        bl = struct.unpack_from('<I', data, off)[0]
        self.bin = data[off + 8:off + 8 + bl]
        self.meshes = {}
        for i, m in enumerate(self.j['meshes']):
            self.meshes[m.get('name') or 'mesh%d' % i] = m
        self._cache = {}

    def _acc(self, i):
        a = self.j['accessors'][i]
        bv = self.j['bufferViews'][a['bufferView']]
        start = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        comps = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        code = {5126: 'f', 5125: 'I', 5123: 'H', 5121: 'B'}[a['componentType']]
        size = struct.calcsize(code)
        n = a['count'] * comps
        stride = bv.get('byteStride', 0)
        arr = array(code)
        if stride and stride != size * comps:
            for k in range(a['count']):
                arr.frombytes(self.bin[start + k * stride:start + k * stride + size * comps])
        else:
            arr.frombytes(self.bin[start:start + n * size])
        if code == 'f' and arr.itemsize != 4:
            raise ValueError('unexpected float size')
        return arr, comps

    def part(self, name):
        if name in self._cache:
            return self._cache[name]
        m = self.meshes[name]
        verts, idx = array('f'), array('I')
        for p in m['primitives']:
            at = p['attributes']
            pos, _ = self._acc(at['POSITION'])
            nrm = self._acc(at['NORMAL'])[0] if 'NORMAL' in at else None
            uv = self._acc(at['TEXCOORD_0'])[0] if 'TEXCOORD_0' in at else None
            n = len(pos) // 3
            base = len(verts) // 8
            for k in range(n):
                verts.extend(pos[k * 3:k * 3 + 3])
                verts.extend(nrm[k * 3:k * 3 + 3] if nrm else (0.0, 0.0, 1.0))
                verts.extend(uv[k * 2:k * 2 + 2] if uv else (0.0, 0.0))
            if 'indices' in p:
                ix, _ = self._acc(p['indices'])
                idx.extend(i + base for i in ix)
            else:
                idx.extend(range(base, base + n))
        self._cache[name] = (verts, idx)
        return verts, idx

    def has(self, name):
        return name in self.meshes


def outfit_parts(model, sleeves='short', collar=1, socks='long', tight=False):
    """Mesh names for an outfit, following the PES kitserver part names."""
    t = '_tight' if tight else ''
    names = ['shirt_out' + t, 'pants_out' + t, 'pants_leg_001', 'socks_' + socks]
    if sleeves == 'gk':
        names.append('sleeve_gk' + t)
    else:
        names.append('sleeve_%s_normal%s' % (sleeves, t))
    c = 'collar_%03d' % collar
    names.append(c if model.has(c) else 'collar_001')
    out = [n for n in names if model.has(n)]
    if not out:  # an unknown model: show everything
        out = list(model.meshes)
    return out


class Mesh:
    """Merged, packed mesh ready for the renderer."""

    def __init__(self, model, names):
        verts, idx = array('f'), array('I')
        for n in names:
            v, i = model.part(n)
            base = len(verts) // 8
            verts.extend(v)
            idx.extend(x + base for x in i)
        self.verts, self.idx = verts, idx
        xs, ys, zs = verts[0::8], verts[1::8], verts[2::8]
        self.lo = (min(xs), min(ys), min(zs))
        self.hi = (max(xs), max(ys), max(zs))
        self.center = tuple((a + b) / 2 for a, b in zip(self.lo, self.hi))
        self.radius = max(b - a for a, b in zip(self.lo, self.hi)) / 2
        self.vbytes = verts.tobytes() if verts.itemsize == 4 else None
        self.ibytes = idx.tobytes() if idx.itemsize == 4 else array('L', idx).tobytes()
        if sys.byteorder != 'little':  # renderer expects little-endian
            v2, i2 = array('f', verts), array('I', idx)
            v2.byteswap()
            i2.byteswap()
            self.vbytes, self.ibytes = v2.tobytes(), i2.tobytes()

    @property
    def ntris(self):
        return len(self.idx) // 3


def render(mesh, tex, yaw, pitch, zoom, w, h, bg=(246, 247, 249), ss=2):
    """Rust renderer: returns PPM bytes, or None when the module is missing."""
    fast = tc._fast
    if fast is None or not hasattr(fast, 'render_kit'):
        return None
    dist = mesh.radius * 4.4 / max(0.3, zoom)
    rgb = fast.render_kit(mesh.vbytes, mesh.ibytes, tex.rgb, tex.w, tex.h,
                          float(yaw), float(pitch), float(dist), mesh.center, w, h, ss, bg)
    return b'P6\n%d %d\n255\n' % (w, h) + rgb


def project_polys(mesh, tex, yaw, pitch, zoom, w, h, step=1):
    """Pure-Python fallback: flat-shaded triangles, back to front.

    Returns [(depth, (x0,y0,x1,y1,x2,y2), '#rrggbb')] for a Tk canvas.
    """
    import math
    v = mesh.verts
    cx, cy, cz = mesh.center
    dist = mesh.radius * 4.4 / max(0.3, zoom)
    sy_, cy_ = math.sin(yaw), math.cos(yaw)
    sp, cp = math.sin(pitch), math.cos(pitch)
    focal = h * 1.9
    nv = len(v) // 8
    P = [None] * nv
    for i in range(nv):
        b = i * 8
        x, y, z = v[b] - cx, v[b + 1] - cy, v[b + 2] - cz
        x1 = x * cy_ + z * sy_
        z1 = -x * sy_ + z * cy_
        y2 = y * cp - z1 * sp
        z2 = y * sp + z1 * cp
        d = max(0.01, dist - z2)
        P[i] = (w * 0.5 + x1 * focal / d, h * 0.5 - y2 * focal / d, d, x1, y2, z2)
    L = (-0.45, 0.55, 0.70)
    ln = math.sqrt(sum(c * c for c in L))
    L = tuple(c / ln for c in L)
    out = []
    ix = mesh.idx
    for t in range(0, len(ix) // 3, step):
        a, b_, c = ix[t * 3], ix[t * 3 + 1], ix[t * 3 + 2]
        pa, pb, pc = P[a], P[b_], P[c]
        ux, uy, uz = pb[3] - pa[3], pb[4] - pa[4], pb[5] - pa[5]
        vx, vy, vz = pc[3] - pa[3], pc[4] - pa[4], pc[5] - pa[5]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        if nz < 0:
            nx, ny, nz = -nx, -ny, -nz
        lam = 0.42 + 0.62 * max(0.0, (nx * L[0] + ny * L[1] + nz * L[2]) / nl)
        u = (v[a * 8 + 6] + v[b_ * 8 + 6] + v[c * 8 + 6]) / 3
        vv = (v[a * 8 + 7] + v[b_ * 8 + 7] + v[c * 8 + 7]) / 3
        r, g, bb = tex.sample(u, vv)
        col = '#%02x%02x%02x' % (min(255, int(r * lam)), min(255, int(g * lam)), min(255, int(bb * lam)))
        out.append(((pa[2] + pb[2] + pc[2]), (pa[0], pa[1], pb[0], pb[1], pc[0], pc[1]), col))
    out.sort(key=lambda o: -o[0])
    return out


# ---------------------------------------------------------------- team badge (emblem)
EMBLEM, EMBLEM_LEN = tc.TEAM + 423, 33


def emblem_name(ted):
    return tc.rstr(ted.u, EMBLEM, EMBLEM_LEN)


def set_emblem_name(ted, name):
    tc.wstr(ted.u, EMBLEM, EMBLEM_LEN, name)
    tc.wbits(ted.u, tc.TEAM + 23, 7, 1, 1 if name else 0)


def _is_kit_name(f):
    import re
    s = os.path.splitext(f)[0].lower()
    words = set(re.split(r'[\s_\-.()]+', s))
    return bool(re.search(r'(?:^|[\s_\-])[pg]\s?\d', s)) or 'screenshot' in s or bool(
        words & {'gk', 'home', 'away', 'third', 'kit', 'goalkeeper'})


def find_badge(ted, team_dir):
    """(path, exact): the emblem PNG the .ted names, else the likeliest logo PNG in the team folder."""
    if not team_dir or not os.path.isdir(team_dir):
        return None, False
    p = find_image(team_dir, emblem_name(ted))
    if p and p.lower().endswith('.png'):
        return p, True
    from .batch import _nk
    keys = {w for w in (_nk(ted.name) + ' ' + _nk(os.path.basename(team_dir))).split() if len(w) > 2 and w != 'FC'}
    best, score = None, -1
    for f in sorted(os.listdir(team_dir)):
        if not f.lower().endswith('.png') or _is_kit_name(f):
            continue
        s = len(set(_nk(f.replace('_', ' ')).split()) & keys) * 10 + ('logo' in f.lower()) * 5
        if s > score:
            best, score = os.path.join(team_dir, f), s
    return best, False


def badge_photo(tkroot, path, size):
    """Tk PhotoImage of a PNG scaled to fit size px."""
    import tkinter as tk
    img = tk.PhotoImage(master=tkroot, file=path)
    side = max(img.width(), img.height())
    if side > size:
        k = -(-side // size)
        small = tk.PhotoImage(master=tkroot)
        small.tk.call(small, 'copy', img, '-subsample', k, k)
        img = small
    elif side * 2 <= size:
        big = tk.PhotoImage(master=tkroot)
        z = size // side
        big.tk.call(big, 'copy', img, '-zoom', z, z)
        img = big
    return img
