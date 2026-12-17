"""Draws the TED Studio icon: a white jersey with a rounded green T on a green pitch tile.\n\nUsage: python make_icon.py OUT_BASENAME  (writes .png, _256.png and .ico)\n"""
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter

S = 1024
SS = 2
W = S * SS
TOP, BOT = (22, 160, 128), (8, 84, 68)


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def tile():
    grad = Image.new('RGB', (W, W))
    d = ImageDraw.Draw(grad)
    for y in range(W):
        d.line([(0, y), (W, y)], fill=lerp(TOP, BOT, y / W))
    # pitch markings
    m = Image.new('L', (W, W), 0)
    md = ImageDraw.Draw(m)
    lw = int(14 * SS)
    md.line([(0, W * 0.5), (W, W * 0.5)], fill=60, width=lw)
    r = W * 0.30
    md.ellipse([W / 2 - r, W / 2 - r, W / 2 + r, W / 2 + r], outline=60, width=lw)
    md.rectangle([W * 0.28, -lw, W * 0.72, W * 0.16], outline=45, width=lw)
    md.rectangle([W * 0.28, W * 0.84, W * 0.72, W + lw], outline=45, width=lw)
    grad = Image.composite(Image.new('RGB', (W, W), (255, 255, 255)), grad, m)
    mask = Image.new('L', (W, W), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, W - 1], radius=int(W * 0.22), fill=255)
    out = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out


def jersey_points():
    p = [(0.36, 0.20), (0.44, 0.17), (0.50, 0.24), (0.56, 0.17), (0.64, 0.20),
         (0.86, 0.31), (0.79, 0.47), (0.70, 0.43), (0.70, 0.83), (0.30, 0.83),
         (0.30, 0.43), (0.21, 0.47), (0.14, 0.31)]
    return [(x * W, y * W) for x, y in p]


def rounded(mask, r):
    """Round every corner of a shape mask (blur + threshold), keeping edges smooth."""
    m = mask.filter(ImageFilter.GaussianBlur(r))
    return m.point(lambda v: 255 if v > 127 else 0).filter(ImageFilter.GaussianBlur(1.2 * SS))


def t_mask():
    """A bold T with rounded corners: a crossbar and a stem, each a rounded rectangle."""
    m = Image.new('L', (W, W), 0)
    d = ImageDraw.Draw(m)
    r = int(0.035 * W)
    d.rounded_rectangle([0.335 * W, 0.385 * W, 0.665 * W, 0.475 * W], radius=r, fill=255)
    d.rounded_rectangle([0.455 * W, 0.385 * W, 0.545 * W, 0.735 * W], radius=r, fill=255)
    # soften the inner corners where bar meets stem
    return rounded(m, 0.012 * W)


def draw():
    img = tile()
    jm = Image.new('L', (W, W), 0)
    ImageDraw.Draw(jm).polygon(jersey_points(), fill=255)
    jm = rounded(jm, 0.022 * W)
    # soft shadow
    sh = Image.new('L', (W, W), 0)
    sh.paste(jm, (0, int(22 * SS)))
    sh = sh.point(lambda v: v * 110 // 255).filter(ImageFilter.GaussianBlur(26 * SS))
    img = Image.composite(Image.new('RGBA', (W, W), (0, 40, 30, 255)), img, sh)
    img = Image.composite(Image.new('RGBA', (W, W), (255, 255, 255, 255)), img, jm)
    # V-neck collar, kept inside the shirt
    cm = Image.new('L', (W, W), 0)
    ImageDraw.Draw(cm).line([(0.43 * W, 0.17 * W), (0.50 * W, 0.245 * W), (0.57 * W, 0.17 * W)], fill=255,
                            width=18 * SS, joint='curve')
    cm = ImageChops.multiply(cm, jm)
    img = Image.composite(Image.new('RGBA', (W, W), (196, 230, 220, 255)), img, cm)
    # the T
    img = Image.composite(Image.new('RGBA', (W, W), (14, 124, 102, 255)), img, t_mask())
    return img.resize((S, S), Image.LANCZOS)


if __name__ == '__main__':
    out = sys.argv[1]
    im = draw()
    im.save(out + '.png')
    im.resize((256, 256), Image.LANCZOS).save(out + '_256.png')
    im.save(out + '.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
