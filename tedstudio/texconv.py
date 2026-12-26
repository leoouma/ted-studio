"""Texture conversion for PES 2021: PNG / JPG / BMP / TGA, DDS and Fox Engine FTEX.

Operations (as in PES Texture Converter 2.0.1, re-implemented from scratch):
    PNG -> FTEX, image -> DDS, DDS -> PNG, DDS -> FTEX, FTEX -> DDS, FTEX -> PNG

The FTEX layout follows Atvaark's FtexTool (MIT licence): a 64-byte header,
16 bytes of mipmap info per level, then the mipmaps (smallest first), each
split into zlib-compressed chunks of at most 16 KiB.  Files are written the
way PES expects them: version 2.03, flags 273, every level inside the .ftex.

The Rust module (tedfast 1.2+) decodes images and compresses blocks quickly;
without it everything below still works in pure Python, only slower (and
JPEG input and BC7 DDS need the Rust module).
"""
import os
import struct
import zlib

try:
    from .tedcore import _fast as _tf
except Exception:  # pragma: no cover
    _tf = None
NATIVE = _tf if (_tf is not None and hasattr(_tf, 'bc_encode')) else None

IMAGE_EXT = ('.png', '.jpg', '.jpeg', '.bmp', '.tga')

# label shown in the app, internal code, bytes per 4x4 block (0 = uncompressed)
DDS_FORMATS = [
    ('DXT5 / BC3', 'bc3'),
    ('DXT1 / BC1', 'bc1'),
    ('DXT1 Binary Alpha / BC1a', 'bc1a'),
    ('DXT3 / BC2', 'bc2'),
    ('DXT5 Normal Map / BC3n', 'bc3n'),
    ('DXT1 Normal Map / BC1n', 'bc1n'),
    ('RGBA (uncompressed)', 'rgba'),
    ('ATI1 / BC4', 'bc4'),
    ('ATI2 / 3Dc / BC5', 'bc5'),
]
BLOCK = {'bc1': 8, 'bc2': 16, 'bc3': 16, 'bc4': 8, 'bc5': 16, 'bc7': 16}
STORE = {'bc1a': 'bc1', 'bc1n': 'bc1', 'bc3n': 'bc3'}      # how a format is stored on disk

# operation codes, in the order the app lists them
OPS = ['png_ftex', 'img_dds', 'dds_png', 'dds_ftex', 'ftex_dds', 'ftex_png']
OP_LABEL = {'png_ftex': 'PNG -> FTEX', 'img_dds': 'PNG/JPG/TGA -> DDS', 'dds_png': 'DDS -> PNG',
            'dds_ftex': 'DDS -> FTEX', 'ftex_dds': 'FTEX -> DDS', 'ftex_png': 'FTEX -> PNG'}
OP_INPUT = {'png_ftex': IMAGE_EXT, 'img_dds': IMAGE_EXT, 'dds_png': ('.dds',), 'dds_ftex': ('.dds',),
            'ftex_dds': ('.ftex',), 'ftex_png': ('.ftex',)}
OP_OUTPUT = {'png_ftex': '.ftex', 'img_dds': '.dds', 'dds_png': '.png', 'dds_ftex': '.ftex',
             'ftex_dds': '.dds', 'ftex_png': '.png'}

# FTEX texture types (FtexTool's FtexTextureType)
FTEX_TYPES = {'diffuse': 0x01000003, 'material': 0x01000001, 'normal': 0x01000009, 'cube': 0x01000007}
NORMAL_SUFFIXES = ('_nrm', '_normal', '_n')


class TexError(Exception):
    pass


def auto_op(path):
    """The operation a file most likely needs (images -> FTEX, DDS -> FTEX, FTEX -> PNG)."""
    ext = os.path.splitext(path)[1].lower()
    if ext in IMAGE_EXT:
        return 'png_ftex'
    if ext == '.dds':
        return 'dds_ftex'
    if ext == '.ftex':
        return 'ftex_png'
    return None


def looks_normal(path):
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    return stem.endswith(NORMAL_SUFFIXES)


# ================================================================ images
class Image:
    __slots__ = ('w', 'h', 'rgba')

    def __init__(self, w, h, rgba):
        self.w, self.h = int(w), int(h)
        self.rgba = bytes(rgba)
        if len(self.rgba) != self.w * self.h * 4:
            raise TexError('image data has the wrong size')

    def has_alpha(self):
        return self.rgba[3::4].count(255) != self.w * self.h


def load_image(path):
    with open(path, 'rb') as f:
        data = f.read()
    ext = os.path.splitext(path)[1].lower()
    if NATIVE is not None:
        try:
            w, h, px = NATIVE.img_decode(data)
            return Image(w, h, px)
        except Exception as e:
            if ext in ('.jpg', '.jpeg'):
                raise TexError('could not read %s: %s' % (os.path.basename(path), e))
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return _png_decode(data)
    if ext == '.tga':
        return _tga_decode(data)
    if data[:2] == b'BM':
        return _bmp_decode(data)
    if ext in ('.jpg', '.jpeg'):
        raise TexError('JPEG files need the Rust engine (tedfast). Save the picture as PNG instead.')
    raise TexError('%s is not a PNG, BMP or TGA picture' % os.path.basename(path))


def png_bytes(img):
    if NATIVE is not None:
        return NATIVE.png_encode(img.w, img.h, img.rgba)
    return _png_encode(img)


def save_png(img, path):
    data = png_bytes(img)
    with open(path, 'wb') as f:
        f.write(data)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _png_decode(data):
    pos, ihdr, idat, plte, trns = 8, None, [], None, None
    while pos < len(data):
        n, typ = struct.unpack('>I4s', data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if typ == b'IHDR':
            ihdr = struct.unpack('>IIBBBBB', body)
        elif typ == b'IDAT':
            idat.append(body)
        elif typ == b'PLTE':
            plte = body
        elif typ == b'tRNS':
            trns = body
        elif typ == b'IEND':
            break
    if not ihdr:
        raise TexError('damaged PNG')
    w, h, depth, ctype, _, _, interlace = ihdr
    if interlace:
        raise TexError('interlaced PNG needs the Rust engine; save it again without interlacing')
    chans = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    if depth not in (8, 16) and not (ctype in (0, 3) and depth in (1, 2, 4)):
        raise TexError('unsupported PNG bit depth %d' % depth)
    bpp = max(1, chans * depth // 8)
    stride = (w * chans * depth + 7) // 8
    raw = zlib.decompress(b''.join(idat))
    prev = bytearray(stride)
    rows = []
    p = 0
    for _ in range(h):
        ft = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, prev))
        elif ft == 3:
            for i in range(stride):
                line[i] = (line[i] + ((line[i - bpp] if i >= bpp else 0) + prev[i]) // 2) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                c = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(a, prev[i], c)) & 255
        rows.append(bytes(line))
        prev = line
    out = bytearray(w * h * 4)
    if depth == 16:
        rows = [r[0::2] for r in rows]
        depth = 8
    for y, r in enumerate(rows):
        o = y * w * 4
        if depth < 8:
            per = 8 // depth
            mask = (1 << depth) - 1
            vals = [(r[i // per] >> (8 - depth * (i % per + 1))) & mask for i in range(w)]
            if ctype == 0:
                vals = [v * 255 // mask for v in vals]
            r = bytes(vals)
        if ctype == 6:
            out[o:o + w * 4] = r
        elif ctype == 2:
            out[o:o + w * 4:4] = r[0::3]
            out[o + 1:o + w * 4:4] = r[1::3]
            out[o + 2:o + w * 4:4] = r[2::3]
            out[o + 3:o + w * 4:4] = b'\xff' * w
        elif ctype == 0:
            for c in range(3):
                out[o + c:o + w * 4:4] = r
            out[o + 3:o + w * 4:4] = b'\xff' * w
        elif ctype == 4:
            for c in range(3):
                out[o + c:o + w * 4:4] = r[0::2]
            out[o + 3:o + w * 4:4] = r[1::2]
        else:  # palette
            pal = [bytes(plte[i * 3:i * 3 + 3]) + bytes([trns[i] if trns and i < len(trns) else 255])
                   for i in range(len(plte) // 3)]
            out[o:o + w * 4] = b''.join(pal[v] for v in r)
    return Image(w, h, out)


def _png_encode(img):
    w, h = img.w, img.h
    raw = b''.join(b'\x00' + img.rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))

    def chunk(t, b):
        return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def _tga_decode(data):
    idlen, cmtype, itype = data[0], data[1], data[2]
    w, h, bpp, desc = struct.unpack('<HHBB', data[12:18])
    if cmtype or itype not in (2, 3, 10, 11) or bpp not in (8, 24, 32):
        raise TexError('unsupported TGA type')
    pos = 18 + idlen
    n = w * h
    px = bpp // 8
    if itype in (2, 3):
        body = data[pos:pos + n * px]
    else:  # RLE
        out = bytearray()
        while len(out) < n * px:
            c = data[pos]
            pos += 1
            k = (c & 0x7f) + 1
            if c & 0x80:
                out += data[pos:pos + px] * k
                pos += px
            else:
                out += data[pos:pos + k * px]
                pos += k * px
        body = bytes(out)
    rgba = bytearray(n * 4)
    if px == 1:
        for c in range(3):
            rgba[c::4] = body
        rgba[3::4] = b'\xff' * n
    else:
        rgba[0::4] = body[2::px]
        rgba[1::4] = body[1::px]
        rgba[2::4] = body[0::px]
        rgba[3::4] = body[3::px] if px == 4 else b'\xff' * n
    if not desc & 0x20:  # bottom-up
        rows = [rgba[y * w * 4:(y + 1) * w * 4] for y in range(h)]
        rgba = b''.join(reversed(rows))
    return Image(w, h, rgba)


def _bmp_decode(data):
    off = struct.unpack('<I', data[10:14])[0]
    w, h, _, bpp, comp = struct.unpack('<iiHHI', data[18:34])
    if bpp not in (24, 32) or comp not in (0, 3):
        raise TexError('unsupported BMP (use 24 or 32 bit)')
    px = bpp // 8
    stride = (w * px + 3) & ~3
    top_down = h < 0
    h = abs(h)
    out = bytearray(w * h * 4)
    for y in range(h):
        sy = y if top_down else h - 1 - y
        row = data[off + sy * stride:off + sy * stride + w * px]
        o = y * w * 4
        out[o:o + w * 4:4] = row[2::px]
        out[o + 1:o + w * 4:4] = row[1::px]
        out[o + 2:o + w * 4:4] = row[0::px]
        out[o + 3:o + w * 4:4] = row[3::px] if px == 4 and comp == 3 else b'\xff' * w
    return Image(w, h, out)


def downsample(img):
    if NATIVE is not None:
        w, h, px = NATIVE.downsample(img.w, img.h, img.rgba)
        return Image(w, h, px)
    w, h, s = img.w, img.h, img.rgba
    nw, nh = max(1, w // 2), max(1, h // 2)
    out = bytearray(nw * nh * 4)
    for y in range(nh):
        r0 = min(2 * y, h - 1) * w * 4
        r1 = min(2 * y + 1, h - 1) * w * 4
        for x in range(nw):
            a = min(2 * x, w - 1) * 4
            b = min(2 * x + 1, w - 1) * 4
            o = (y * nw + x) * 4
            for c in range(4):
                out[o + c] = (s[r0 + a + c] + s[r0 + b + c] + s[r1 + a + c] + s[r1 + b + c] + 2) >> 2
    return Image(nw, nh, out)


def thumbnail(img, size=256):
    while max(img.w, img.h) > size * 2:
        img = downsample(img)
    if max(img.w, img.h) > size:
        img = downsample(img)
    return img


# ================================================================ block compression (pure Python fallback)
def _565(c):
    return ((c[0] >> 3) << 11) | ((c[1] >> 2) << 5) | (c[2] >> 3)


def _un565(v):
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))


def _block_pixels(img, bx, by):
    w, h, s = img.w, img.h, img.rgba
    px = []
    for y in range(4):
        sy = min(by * 4 + y, h - 1)
        for x in range(4):
            sx = min(bx * 4 + x, w - 1)
            o = (sy * w + sx) * 4
            px.append(s[o:o + 4])
    return px


def _enc_colour(px, punch=False):
    use = [p for p in px if not punch or p[3] >= 128]
    if not use:
        return struct.pack('<HHI', 0, 0, 0xffffffff)
    # range fit along the axis between the darkest and brightest colours
    lum = [p[0] * 2 + p[1] * 4 + p[2] for p in use]
    lo = use[lum.index(min(lum))]
    hi = use[lum.index(max(lum))]
    c0, c1 = _565(hi), _565(lo)
    has_t = punch and len(use) < len(px)
    if has_t:
        if c0 > c1:
            c0, c1 = c1, c0
    else:
        if c0 < c1:
            c0, c1 = c1, c0
        if c0 == c1:
            if c1 > 0:
                c1 -= 1
            else:
                c0 += 1
    e0, e1 = _un565(c0), _un565(c1)
    if c0 > c1:
        pal = [e0, e1, tuple((2 * a + b + 1) // 3 for a, b in zip(e0, e1)),
               tuple((a + 2 * b + 1) // 3 for a, b in zip(e0, e1))]
    else:
        pal = [e0, e1, tuple((a + b) // 2 for a, b in zip(e0, e1)), None]
    bits = 0
    for i, p in enumerate(px):
        if has_t and p[3] < 128:
            idx = 3
        else:
            best, idx = None, 0
            for k, q in enumerate(pal):
                if q is None:
                    continue
                d = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2
                if best is None or d < best:
                    best, idx = d, k
        bits |= idx << (2 * i)
    return struct.pack('<HHI', c0, c1, bits)


def _enc_alpha(vals):
    a0, a1 = max(vals), min(vals)
    if a0 == a1:
        return struct.pack('<BB', a0, a1) + b'\0' * 6
    pal = [a0, a1] + [((6 - k) * a0 + k * a1 + 3) // 7 for k in range(1, 7)]
    bits = 0
    for i, v in enumerate(vals):
        idx = min(range(8), key=lambda k: abs(pal[k] - v))
        bits |= idx << (3 * i)
    return struct.pack('<BB', a0, a1) + bits.to_bytes(6, 'little')


def _py_encode(fmt, img):
    bw, bh = max(1, (img.w + 3) // 4), max(1, (img.h + 3) // 4)
    out = bytearray()
    for by in range(bh):
        for bx in range(bw):
            px = _block_pixels(img, bx, by)
            if fmt == 'bc1':
                out += _enc_colour([(p[0], p[1], p[2], 255) for p in px])
            elif fmt == 'bc1a':
                out += _enc_colour(px, punch=True)
            elif fmt == 'bc2':
                bits = 0
                for i, p in enumerate(px):
                    bits |= (p[3] >> 4) << (4 * i)
                out += bits.to_bytes(8, 'little') + _enc_colour(px)
            elif fmt == 'bc3':
                out += _enc_alpha([p[3] for p in px]) + _enc_colour(px)
            elif fmt == 'bc4':
                out += _enc_alpha([p[0] for p in px])
            elif fmt == 'bc5':
                out += _enc_alpha([p[0] for p in px]) + _enc_alpha([p[1] for p in px])
    return bytes(out)


def _dec_colour(b, four=False):
    c0, c1, bits = struct.unpack('<HHI', b)
    e0, e1 = _un565(c0), _un565(c1)
    if c0 > c1 or four:
        pal = [e0 + (255,), e1 + (255,), tuple((2 * a + b + 1) // 3 for a, b in zip(e0, e1)) + (255,),
               tuple((a + 2 * b + 1) // 3 for a, b in zip(e0, e1)) + (255,)]
    else:
        pal = [e0 + (255,), e1 + (255,), tuple((a + b) // 2 for a, b in zip(e0, e1)) + (255,), (0, 0, 0, 0)]
    return [pal[(bits >> (2 * i)) & 3] for i in range(16)]


def _dec_alpha(b):
    a0, a1 = b[0], b[1]
    if a0 > a1:
        pal = [a0, a1] + [((7 - k) * a0 + k * a1) // 7 for k in range(1, 7)]
    else:
        pal = [a0, a1] + [((5 - k) * a0 + k * a1) // 5 for k in range(1, 5)] + [0, 255]
    bits = int.from_bytes(b[2:8], 'little')
    return [pal[(bits >> (3 * i)) & 7] for i in range(16)]


def _py_decode(fmt, w, h, data):
    bw, bh = max(1, (w + 3) // 4), max(1, (h + 3) // 4)
    bs = BLOCK[fmt]
    out = bytearray(w * h * 4)
    for by in range(bh):
        for bx in range(bw):
            b = data[(by * bw + bx) * bs:(by * bw + bx + 1) * bs]
            if fmt == 'bc1':
                px = _dec_colour(b)
            elif fmt == 'bc2':
                cols = _dec_colour(b[8:], True)
                al = int.from_bytes(b[:8], 'little')
                px = [c[:3] + (((al >> (4 * i)) & 15) * 17,) for i, c in enumerate(cols)]
            elif fmt == 'bc3':
                cols = _dec_colour(b[8:], True)
                al = _dec_alpha(b[:8])
                px = [c[:3] + (a,) for c, a in zip(cols, al)]
            elif fmt == 'bc4':
                px = [(v, v, v, 255) for v in _dec_alpha(b)]
            elif fmt == 'bc5':
                px = [(r, g, 0, 255) for r, g in zip(_dec_alpha(b[:8]), _dec_alpha(b[8:]))]
            else:
                raise TexError('%s textures need the Rust engine (tedfast)' % fmt.upper())
            for i, p in enumerate(px):
                x, y = bx * 4 + (i & 3), by * 4 + (i >> 2)
                if x < w and y < h:
                    o = (y * w + x) * 4
                    out[o:o + 4] = bytes(p)
    return bytes(out)


def bc_encode(fmt, img, fast=False):
    if NATIVE is not None:
        return NATIVE.bc_encode(fmt, img.w, img.h, img.rgba, fast)
    return _py_encode(fmt, img)


def bc_decode(fmt, w, h, data):
    if NATIVE is not None:
        return NATIVE.bc_decode(fmt, w, h, data)
    return _py_decode(fmt, w, h, data)


# ================================================================ DDS
DDSD_CAPS, DDSD_HEIGHT, DDSD_WIDTH, DDSD_PITCH, DDSD_PIXELFORMAT = 0x1, 0x2, 0x4, 0x8, 0x1000
DDSD_MIPMAPCOUNT, DDSD_LINEARSIZE = 0x20000, 0x80000
DDPF_ALPHAPIXELS, DDPF_FOURCC, DDPF_RGB, DDPF_LUMINANCE = 0x1, 0x4, 0x40, 0x20000
FOURCC = {b'DXT1': 'bc1', b'DXT2': 'bc2', b'DXT3': 'bc2', b'DXT4': 'bc3', b'DXT5': 'bc3', b'ATI1': 'bc4',
          b'BC4U': 'bc4', b'ATI2': 'bc5', b'BC5U': 'bc5'}
DXGI = {71: 'bc1', 72: 'bc1', 74: 'bc2', 75: 'bc2', 77: 'bc3', 78: 'bc3', 80: 'bc4', 83: 'bc5', 98: 'bc7', 99: 'bc7',
        28: 'rgba', 29: 'rgba', 87: 'bgra', 91: 'bgra', 61: 'l8'}


class Texture:
    """Pixel data as stored in a DDS: one byte string per mipmap level (largest first)."""

    def __init__(self, fmt, w, h, levels):
        self.fmt, self.w, self.h, self.levels = fmt, w, h, list(levels)

    def level_size(self, w, h):
        return level_size(self.fmt, w, h)


def level_size(fmt, w, h):
    w, h = max(1, w), max(1, h)
    if fmt in BLOCK:
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * BLOCK[fmt]
    return w * h * {'l8': 1}.get(fmt, 4)


def _split_levels(fmt, w, h, count, data):
    levels, pos = [], 0
    for _ in range(max(1, count)):
        n = level_size(fmt, w, h)
        if pos + n > len(data):
            if not levels:
                raise TexError('DDS data is truncated: expected at least %d bytes, found %d' % (n, len(data)))
            break
        levels.append(data[pos:pos + n])
        pos += n
        w, h = max(1, w // 2), max(1, h // 2)
    return levels


def read_dds(path):
    with open(path, 'rb') as f:
        data = f.read()
    return parse_dds(data)


def parse_dds(data):
    if data[:4] != b'DDS ' or len(data) < 128:
        raise TexError('not a DDS file')
    (size, flags, h, w, pitch, depth, mips) = struct.unpack('<7I', data[4:32])
    pf = data[76:108]
    _, pflags, fourcc, bits, rm, gm, bm, am = struct.unpack('<II4s5I', pf)
    pos = 128
    fmt = None
    if pflags & DDPF_FOURCC:
        if fourcc == b'DX10':
            dxgi = struct.unpack('<I', data[128:132])[0]
            pos = 148
            fmt = DXGI.get(dxgi)
            if fmt is None:
                raise TexError('DDS format is not supported by the built-in decoder (DXGI %d)' % dxgi)
        else:
            fmt = FOURCC.get(fourcc)
            if fmt is None:
                raise TexError('DDS format %s is not supported' % fourcc.decode('latin-1', 'replace'))
    elif pflags & (DDPF_RGB | DDPF_LUMINANCE):
        if bits == 8 and pflags & DDPF_LUMINANCE:
            fmt = 'l8'
        elif bits == 32 and (rm, gm, bm) == (0xff0000, 0xff00, 0xff):
            fmt = 'bgra' if pflags & DDPF_ALPHAPIXELS else 'bgrx'
        elif bits == 32 and (rm, gm, bm) == (0xff, 0xff00, 0xff0000):
            fmt = 'rgba' if pflags & DDPF_ALPHAPIXELS else 'rgbx'
        elif bits == 24 and (rm, gm, bm) == (0xff0000, 0xff00, 0xff):
            fmt = 'bgr'
        else:
            raise TexError('uncompressed DDS layout is not supported (%d bit)' % bits)
    else:
        raise TexError('DDS pixel format is not supported')
    count = mips if (flags & DDSD_MIPMAPCOUNT and mips) else 1
    if fmt in ('bgr',):
        img = _from_raw(fmt, w, h, data[pos:pos + w * h * 3])
        return Texture('bgra', w, h, [_to_raw('bgra', img)])
    if fmt in ('bgrx', 'rgbx'):
        lv = _split_levels('rgba', w, h, count, data[pos:])
        return Texture(fmt, w, h, lv)
    return Texture(fmt, w, h, _split_levels(fmt, w, h, count, data[pos:]))


def _from_raw(fmt, w, h, raw):
    n = w * h
    if fmt == 'rgba':
        return Image(w, h, raw[:n * 4])
    out = bytearray(n * 4)
    if fmt in ('bgra', 'bgrx'):
        out[0::4], out[1::4], out[2::4] = raw[2:n * 4:4], raw[1:n * 4:4], raw[0:n * 4:4]
        out[3::4] = raw[3:n * 4:4] if fmt == 'bgra' else b'\xff' * n
    elif fmt == 'rgbx':
        out[:] = raw[:n * 4]
        out[3::4] = b'\xff' * n
    elif fmt == 'bgr':
        out[0::4], out[1::4], out[2::4] = raw[2:n * 3:3], raw[1:n * 3:3], raw[0:n * 3:3]
        out[3::4] = b'\xff' * n
    elif fmt == 'l8':
        for c in range(3):
            out[c::4] = raw[:n]
        out[3::4] = b'\xff' * n
    return Image(w, h, out)


def _to_raw(fmt, img):
    if fmt == 'rgba':
        return img.rgba
    s = img.rgba
    out = bytearray(len(s))
    if fmt == 'bgra':
        out[0::4], out[1::4], out[2::4], out[3::4] = s[2::4], s[1::4], s[0::4], s[3::4]
        return bytes(out)
    if fmt == 'l8':
        return bytes(s[0::4])
    raise TexError('cannot store %s' % fmt)


def decode_texture(tex, level=0):
    w, h = max(1, tex.w >> level), max(1, tex.h >> level)
    raw = tex.levels[level]
    if tex.fmt in BLOCK:
        return Image(w, h, bc_decode(tex.fmt, w, h, raw))
    return _from_raw(tex.fmt, w, h, raw)


def write_dds(path, tex):
    with open(path, 'wb') as f:
        f.write(dds_bytes(tex))


def dds_bytes(tex):
    fmt, w, h, n = tex.fmt, tex.w, tex.h, len(tex.levels)
    flags = DDSD_CAPS | DDSD_HEIGHT | DDSD_WIDTH | DDSD_PIXELFORMAT
    caps = 0x1000
    if n > 1:
        flags |= DDSD_MIPMAPCOUNT
        caps |= 0x400008
    dx10 = None
    if fmt in BLOCK:
        flags |= DDSD_LINEARSIZE
        pitch = level_size(fmt, w, h)
        if fmt == 'bc7':
            pf = struct.pack('<II4s5I', 32, DDPF_FOURCC, b'DX10', 0, 0, 0, 0, 0)
            dx10 = struct.pack('<5I', 98, 3, 0, 1, 0)
        else:
            cc = {'bc1': b'DXT1', 'bc2': b'DXT3', 'bc3': b'DXT5', 'bc4': b'ATI1', 'bc5': b'ATI2'}[fmt]
            pf = struct.pack('<II4s5I', 32, DDPF_FOURCC, cc, 0, 0, 0, 0, 0)
    else:
        flags |= DDSD_PITCH
        if fmt == 'l8':
            pitch = w
            pf = struct.pack('<II4s5I', 32, DDPF_LUMINANCE, b'\0\0\0\0', 8, 0xff, 0, 0, 0)
        else:
            pitch = w * 4
            pf = struct.pack('<II4s5I', 32, DDPF_RGB | DDPF_ALPHAPIXELS, b'\0\0\0\0', 32,
                             0xff0000, 0xff00, 0xff, 0xff000000)
    head = (b'DDS ' + struct.pack('<7I', 124, flags, h, w, pitch, 0, n if n > 1 else 0) + b'\0' * 44 + pf +
            struct.pack('<5I', caps, 0, 0, 0, 0))
    return head + (dx10 or b'') + b''.join(tex.levels)


def apply_alpha(img, mode, mask_path=None):
    if mode == 'opaque':
        px = bytearray(img.rgba)
        px[3::4] = b'\xff' * (img.w * img.h)
        return Image(img.w, img.h, px)
    if mode == 'mask':
        if not mask_path:
            raise TexError('choose a PNG alpha mask first')
        m = load_image(mask_path)
        if (m.w, m.h) != (img.w, img.h):
            m = _resize_nearest(m, img.w, img.h)
        # like ImageMagick's CopyOpacity: the mask's alpha if it has one, else its brightness
        a = m.rgba[3::4] if m.has_alpha() else bytes((r * 299 + g * 587 + b * 114) // 1000
                                                     for r, g, b in zip(m.rgba[0::4], m.rgba[1::4], m.rgba[2::4]))
        px = bytearray(img.rgba)
        px[3::4] = a
        return Image(img.w, img.h, px)
    return img


def _resize_nearest(img, w, h):
    out = bytearray(w * h * 4)
    xs = [min(img.w - 1, x * img.w // w) * 4 for x in range(w)]
    for y in range(h):
        row = img.rgba[min(img.h - 1, y * img.h // h) * img.w * 4:]
        o = y * w * 4
        out[o:o + w * 4] = b''.join(row[x:x + 4] for x in xs)
    return Image(w, h, out)


def _swizzle_normal(img, fmt):
    px = bytearray(img.rgba)
    n = img.w * img.h
    if fmt == 'bc3n':        # DXT5nm: X in alpha, Y in green
        px[3::4] = img.rgba[0::4]
        px[0::4] = b'\xff' * n
        px[2::4] = b'\x00' * n
    else:                    # BC1n: X and Y, blue cleared
        px[2::4] = b'\x00' * n
        px[3::4] = b'\xff' * n
    return Image(img.w, img.h, px)


def encode_texture(img, fmt='bc3', mipmaps=True, fast=False, progress=None):
    """Compress an image into a Texture with an optional full mipmap chain."""
    store = STORE.get(fmt, fmt)
    if fmt in ('bc3n', 'bc1n'):
        img = _swizzle_normal(img, fmt)
    levels = []
    cur = img
    while True:
        if store in BLOCK:
            levels.append(bc_encode(fmt if fmt in ('bc1', 'bc1a') else store, cur, fast))
        else:
            levels.append(_to_raw('bgra' if store == 'rgba' else store, cur))
        if progress:
            progress(len(levels))
        if not mipmaps or (cur.w == 1 and cur.h == 1):
            break
        cur = downsample(cur)
    return Texture('bgra' if store == 'rgba' else store, img.w, img.h, levels)


# ================================================================ FTEX
FTEX_MAGIC = b'FTEX'
FTEX_203 = struct.pack('<f', 2.03)
FTEX_204 = struct.pack('<f', 2.04)
FTEX_PIXEL = {0: 'bgra', 1: 'l8', 2: 'bc1', 3: 'bc2', 4: 'bc3', 10: 'bc4', 11: 'bc7'}
PIXEL_FTEX = {'bgra': 0, 'l8': 1, 'bc1': 2, 'bc2': 3, 'bc3': 4, 'bc4': 10, 'bc7': 11}
CHUNK = 16384


class FtexInfo:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def read_ftex(path):
    with open(path, 'rb') as f:
        data = f.read()
    folder, base = os.path.split(path)
    stem = os.path.splitext(base)[0]

    def ftexs(n):
        p = os.path.join(folder, '%s.%d.ftexs' % (stem, n))
        if not os.path.exists(p):
            raise TexError('subtexture file %s not found' % os.path.basename(p))
        with open(p, 'rb') as f:
            return f.read()
    return parse_ftex(data, ftexs)


def parse_ftex(data, ftexs_loader=None):
    if data[:4] != FTEX_MAGIC or data[4:8] not in (FTEX_203, FTEX_204):
        raise TexError('Unexpected FTEX magic number 0x%s' % data[:8][::-1].hex().upper())
    (ptype, w, h, depth, mips, nrt, flags, one, zero, ttype, nfiles, nadd) = struct.unpack('<hhhhBBhIIIBB', data[8:34])
    if one not in (0, 1):
        raise TexError('Unexpected FTEX header value %d' % one)
    fmt = FTEX_PIXEL.get(ptype)
    if fmt is None:
        raise TexError('Unknown PixelFormatType %d' % ptype)
    infos = []
    for i in range(mips):
        o = 64 + 16 * i
        off, dsize, size, idx, fno, chunks = struct.unpack('<iiiBBh', data[o:o + 16])
        infos.append((off, dsize, size, idx, fno, chunks))
    files = {0: data}
    levels = []
    for off, dsize, size, idx, fno, chunks in infos:
        if fno not in files:
            if ftexs_loader is None:
                raise TexError('subtexture file %d not found' % fno)
            files[fno] = ftexs_loader(fno)
        src = files[fno]
        if chunks == 0:
            levels.append(src[off:off + dsize])
            continue
        buf = bytearray()
        for c in range(chunks):
            csize, usize, enc = struct.unpack('<hhI', src[off + 8 * c:off + 8 * c + 8])
            csize &= 0xffff
            usize &= 0xffff
            start = off + ((enc - 0x80000000) if enc > 0x80000000 else enc)
            piece = src[start:start + csize]
            buf += zlib.decompress(piece) if csize != usize else piece
        if len(buf) != dsize:
            raise TexError('Invalid FTEX chunk size %d (expected %d)' % (len(buf), dsize))
        levels.append(bytes(buf))
    info = FtexInfo(pixel_type=ptype, fmt=fmt, w=w, h=h, depth=depth, mips=mips, nrt=nrt, flags=flags,
                    texture_type=ttype, ftexs=nfiles)
    return info, Texture(fmt, w, h, levels)


def ftex_bytes(tex, texture_type='diffuse'):
    if tex.fmt not in PIXEL_FTEX:
        raise TexError('%s textures cannot be stored in FTEX; pick DXT1, DXT3, DXT5, BC4 or RGBA'
                       % tex.fmt.upper())
    if tex.w > 32767 or tex.h > 32767:
        raise TexError('texture too large for FTEX')
    ttype = FTEX_TYPES.get(texture_type, texture_type) if isinstance(texture_type, str) else texture_type
    n = len(tex.levels)
    head_size = 64 + 16 * n
    body = bytearray()
    placed = {}
    # smallest level first, as FtexTool writes them
    for i in reversed(range(n)):
        raw = tex.levels[i]
        base = head_size + len(body)
        pieces = [raw[p:p + CHUNK] for p in range(0, len(raw), CHUNK)] or [b'']
        index = bytearray()
        payload = bytearray()
        data_pos = 8 * len(pieces)
        for piece in pieces:
            comp = zlib.compress(piece)
            if len(pieces) == 1 and len(piece) <= len(comp):
                index += struct.pack('<hhI', len(piece), len(piece), 8 | 0x80000000)
                payload += piece
            else:
                index += struct.pack('<hhI', len(comp), len(piece), data_pos + len(payload))
                payload += comp
        block = index + payload
        pad = (-(base + len(block))) % 16
        block += b'\0' * pad
        placed[i] = (base, len(raw), len(block), len(pieces))
        body += block + b'\0' * 8
    head = (FTEX_MAGIC + FTEX_203 +
            struct.pack('<hhhhBBhIIIBBBBIII', PIXEL_FTEX[tex.fmt], tex.w, tex.h, 1, n, 2, 273, 1, 0, ttype,
                        0, 0, 0, 0, 0, 0, 0) + b'\0' * 16)
    for i in range(n):
        base, dsize, size, chunks = placed[i]
        head += struct.pack('<iiiBBh', base, dsize, size, i, 0, chunks)
    return bytes(head) + bytes(body)


def write_ftex(path, tex, texture_type='diffuse'):
    data = ftex_bytes(tex, texture_type)
    with open(path, 'wb') as f:
        f.write(data)


# ================================================================ jobs
class Options:
    def __init__(self, op=None, dds_format='bc3', mipmaps=True, fast=False, alpha='keep', alpha_mask='',
                 ftex_type='auto', keep_dds=False, output=''):
        self.op, self.dds_format, self.mipmaps, self.fast = op, dds_format, mipmaps, fast
        self.alpha, self.alpha_mask, self.ftex_type = alpha, alpha_mask, ftex_type
        self.keep_dds, self.output = keep_dds, output


def check_input(path, op):
    ext = os.path.splitext(path)[1].lower()
    if ext not in OP_INPUT[op]:
        raise TexError('File "%s" has extension "%s" but the selected operation expects %s input.'
                       % (os.path.basename(path), ext, '/'.join(e.strip('.').upper() for e in OP_INPUT[op])))


def out_path(src, op, output=''):
    folder = output or os.path.dirname(src)
    return os.path.join(folder, os.path.splitext(os.path.basename(src))[0] + OP_OUTPUT[op])


def convert(src, opts, progress=None):
    """Convert one file. Returns the list of files written."""
    op = opts.op or auto_op(src)
    if op is None:
        raise TexError('%s is not a supported texture' % os.path.basename(src))
    check_input(src, op)
    dst = out_path(src, op, opts.output)
    if opts.output:
        os.makedirs(opts.output, exist_ok=True)
    ttype = opts.ftex_type
    if ttype == 'auto':
        ttype = 'normal' if looks_normal(src) else 'diffuse'
    written = []
    if op in ('png_ftex', 'img_dds'):
        img = apply_alpha(load_image(src), opts.alpha, opts.alpha_mask)
        fmt = opts.dds_format
        if op == 'png_ftex' and fmt == 'bc5':
            raise TexError('BC5 textures cannot be stored in FTEX; pick DXT5 Normal Map / BC3n')
        tex = encode_texture(img, fmt, opts.mipmaps, opts.fast, progress)
        if op == 'img_dds' or opts.keep_dds:
            p = dst if op == 'img_dds' else os.path.splitext(dst)[0] + '.dds'
            write_dds(p, tex)
            written.append(p)
        if op == 'png_ftex':
            write_ftex(dst, tex, ttype)
            written.append(dst)
    elif op == 'dds_png':
        save_png(decode_texture(read_dds(src)), dst)
        written.append(dst)
    elif op == 'dds_ftex':
        tex = read_dds(src)
        if tex.fmt in ('rgbx', 'bgrx', 'rgba'):
            tex = Texture('bgra', tex.w, tex.h, [_to_raw('bgra', _from_raw(tex.fmt, max(1, tex.w >> i), max(1, tex.h >> i), lv))
                                                 for i, lv in enumerate(tex.levels)])
        write_ftex(dst, tex, ttype)
        written.append(dst)
    elif op == 'ftex_dds':
        _, tex = read_ftex(src)
        write_dds(dst, tex)
        written.append(dst)
    elif op == 'ftex_png':
        _, tex = read_ftex(src)
        save_png(decode_texture(tex), dst)
        written.append(dst)
    return written


def preview(path, size=256):
    """A small RGBA Image of any supported file, for the converter's preview."""
    ext = os.path.splitext(path)[1].lower()
    if ext == '.dds':
        tex = read_dds(path)
    elif ext == '.ftex':
        tex = read_ftex(path)[1]
    else:
        return thumbnail(load_image(path), size)
    # use the smallest level that is still at least `size` wide
    lv = 0
    while lv + 1 < len(tex.levels) and max(tex.w >> (lv + 1), tex.h >> (lv + 1)) >= size:
        lv += 1
    return thumbnail(decode_texture(tex, lv), size)


def describe(path):
    """One line about a texture file: size, format, mipmaps."""
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == '.dds':
            t = read_dds(path)
            return '%d×%d · %s · %d mip' % (t.w, t.h, t.fmt.upper(), len(t.levels))
        if ext == '.ftex':
            info, t = read_ftex(path)
            kind = {v: k for k, v in FTEX_TYPES.items()}.get(info.texture_type, hex(info.texture_type))
            return '%d×%d · %s · %d mip · %s' % (t.w, t.h, t.fmt.upper(), len(t.levels), kind)
        if ext == '.png':
            with open(path, 'rb') as f:
                head = f.read(24)
            w, h = struct.unpack('>II', head[16:24])
            return '%d×%d · PNG' % (w, h)
        return ext.strip('.').upper()
    except Exception as e:
        return str(e)


def main(argv=None):
    """Command line: python -m tedstudio.texconv [options] files..."""
    import argparse
    ap = argparse.ArgumentParser(prog='texconv', description='Convert PES textures between PNG, DDS and FTEX.')
    ap.add_argument('files', nargs='+')
    ap.add_argument('--op', choices=[o.replace('_', '-') for o in OPS], help='default: chosen from the file type')
    ap.add_argument('-o', '--output', default='', help='output folder (default: next to each file)')
    ap.add_argument('-f', '--format', default='bc3', choices=[c for _, c in DDS_FORMATS])
    ap.add_argument('--no-mips', action='store_true')
    ap.add_argument('--fast', action='store_true')
    ap.add_argument('--alpha', default='keep', choices=['keep', 'opaque', 'mask'])
    ap.add_argument('--mask', default='')
    ap.add_argument('-t', '--type', default='auto', choices=['auto'] + list(FTEX_TYPES))
    ap.add_argument('--keep-dds', action='store_true')
    a = ap.parse_args(argv)
    opts = Options(a.op.replace('-', '_') if a.op else None, a.format, not a.no_mips, a.fast, a.alpha, a.mask,
                   a.type, a.keep_dds, a.output)
    bad = 0
    for f in a.files:
        try:
            for p in convert(f, opts):
                print('OK   ', p)
        except Exception as e:
            bad += 1
            print('FAIL ', f, '-', e)
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
