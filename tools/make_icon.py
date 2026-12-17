"""Draws the TED Studio icon: a white jersey with a green T on a green pitch tile."""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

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


def draw():
    img = tile()
    pts = jersey_points()
    # soft shadow
    sh = Image.new('L', (W, W), 0)
    ImageDraw.Draw(sh).polygon([(x, y + 22 * SS) for x, y in pts], fill=110)
    sh = sh.filter(ImageFilter.GaussianBlur(26 * SS))
    img = Image.composite(Image.new('RGBA', (W, W), (0, 40, 30, 255)), img, sh)
    d = ImageDraw.Draw(img)
    d.polygon(pts, fill=(255, 255, 255, 255))
    # collar
    d.line([(0.44 * W, 0.17 * W), (0.50 * W, 0.24 * W), (0.56 * W, 0.17 * W)], fill=(210, 236, 229, 255), width=16 * SS)
    # sleeve cuffs
    d.line([(0.86 * W, 0.31 * W), (0.79 * W, 0.47 * W)], fill=(14, 124, 102, 255), width=20 * SS)
    d.line([(0.14 * W, 0.31 * W), (0.21 * W, 0.47 * W)], fill=(14, 124, 102, 255), width=20 * SS)
    # the T
    try:
        f = ImageFont.truetype(sys.argv[2] if len(sys.argv) > 2 else 'DejaVuSans-Bold.ttf', int(0.40 * W))
    except OSError:
        f = ImageFont.load_default()
    box = d.textbbox((0, 0), 'T', font=f)
    tw, th = box[2] - box[0], box[3] - box[1]
    d.text((W / 2 - tw / 2 - box[0], 0.555 * W - th / 2 - box[1]), 'T', font=f, fill=(14, 124, 102, 255))
    return img.resize((S, S), Image.LANCZOS)


if __name__ == '__main__':
    out = sys.argv[1]
    im = draw()
    im.save(out + '.png')
    im.resize((256, 256), Image.LANCZOS).save(out + '_256.png')
    im.save(out + '.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
