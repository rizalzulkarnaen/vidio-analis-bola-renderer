#!/usr/bin/env python3
"""Port 1:1 main.js (canvas 2D) -> PIL, untuk fast-path render Vidio Analis Bola.
Usage: python3 fast_pil.py <frame_dir> "name:t,name:t,..."
Menulis <frame_dir>/<name>.png (RGB, compress_level=1).

Strategi kecepatan: layer statis di-render SEKALI lalu di-crop ke bbox konten;
per frame hanya composite kecil + gambar bar statistik yang berubah.
"""
import sys, os
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
CREAM = (247, 241, 229); NAVY = (28, 43, 90); RED = (217, 43, 43)
MUTED = (138, 130, 114); CARD = (255, 255, 255); TRACK = (237, 230, 214)
DIV = (233, 225, 207); SHADOW = (28, 43, 90, 26)
FONT_DIR = os.environ.get('FONT_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts'))

F700 = lambda s: ImageFont.truetype(f'{FONT_DIR}/Baloo2-700.ttf', s)
F800 = lambda s: ImageFont.truetype(f'{FONT_DIR}/Baloo2-800.ttf', s)

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))
def eo(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3

# ---------- helpers menggambar (koordinat canvas -> PIL) ----------
def rr(d, x, y, w, h, r, fill):
    d.rounded_rectangle([x, y, x + w - 1, y + h - 1], radius=r, fill=fill)
def circ(d, cx, cy, r, fill):
    d.ellipse([cx - r, cy - r, cx + r - 1, cy + r - 1], fill=fill)
def txt(d, x, y, s, font, fill, anchor):
    # Canvas textBaseline 'middle' menempatkan teks ~0.105*size LEBIH TINGGI
    # daripada anchor 'm' PIL (diukur dari ground truth: 13px @120px, ~4.5px @46px).
    if len(anchor) == 2 and anchor[1] == 'm':
        y = y - round(0.105 * font.size)
    d.text((x, y), s, font=font, fill=fill, anchor=anchor)

def text_spaced(d, xc, y, s, font, fill, spacing=8):
    """canvas letterSpacing=8px, align center, baseline alphabetic.
    Canvas menghitung spacing SETELAH tiap glyph termasuk yang terakhir
    (total = sum + spacing*n), sehingga teks bergeser 4px ke kiri vs (n-1)."""
    widths = [font.getlength(ch) for ch in s]
    total = sum(widths) + spacing * len(s)
    x = xc - total / 2
    for ch, w in zip(s, widths):
        d.text((x, y), ch, font=font, fill=fill, anchor='ls')
        x += w + spacing

def crop_layer(img):
    """Crop RGBA layer ke bbox konten; kembalikan (img_cropped, ox, oy)."""
    bb = img.getbbox()
    if bb is None:
        return img.crop((0, 0, 1, 1)), 0, 0
    return img.crop(bb), bb[0], bb[1]

def with_alpha(layer, a):
    if a >= 1.0:
        return layer
    al = layer.getchannel('A').point(lambda v: int(v * a))
    out = layer.copy()
    out.putalpha(al)
    return out

# ---------- layer statis (dibuat sekali) ----------
def build_base_bg():
    img = Image.new('RGBA', (W, H), CREAM + (255,))
    d = ImageDraw.Draw(img)
    text_spaced(d, W // 2, 96, 'VIDIO ANALIS BOLA', F700(34), NAVY + (255,))
    return img

def build_base1():
    """cream + brand + hiasan + garis merah (scene1, tanpa pill/teks besar/tanggal)."""
    img = build_base_bg()
    # Lingkaran hiasan 5% navy: HARUS di-composite (ImageDraw di RGBA me-replace,
    # bukan blend — kalau langsung digambar, convert('RGB') membuatnya solid navy).
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.ellipse([930 - 150, 260 - 150, 930 + 150 - 1, 260 + 150 - 1], fill=(28, 43, 90, 13))
    d.ellipse([120 - 180, 1560 - 180, 120 + 180 - 1, 1560 + 180 - 1], fill=(28, 43, 90, 13))
    img.alpha_composite(ov)
    d = ImageDraw.Draw(img)
    rr(d, 330, 1130, 420, 16, 8, RED + (255,))
    return img

def build_pill():
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rr(d, 230, 600, 620, 64, 32, RED + (255,))
    txt(d, W // 2, 632, 'LIGA INGGRIS \u2022 MATCHDAY 14', F700(36), (255, 255, 255, 255), 'mm')
    return crop_layer(img)

def build_bigtext():
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    txt(d, W // 2, 900, '7 LAGA', F800(185), NAVY + (255,), 'ms')
    txt(d, W // 2, 1090, 'SEMALAM', F800(185), NAVY + (255,), 'ms')
    return crop_layer(img)

def build_date():
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    txt(d, W // 2, 1260, 'Sabtu, 5 Desember 2026', F700(54), NAVY + (255,), 'ms')
    return crop_layer(img)

def build_subtitle(text):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rr(d, 60, 1740, 960, 92, 46, NAVY + (255,))
    txt(d, W // 2, 1786, text, F700(42), (255, 255, 255, 255), 'mm')
    return crop_layer(img)

SCORERS = [('Caicedo', "17'"), ('Emegha', "82'"), ('Est\u00eav\u00e3o', "87'")]
STATS = [
    ('xG', '2.73 \u2013 0.65', 2.73, 0.65),
    ('Tembakan', '23 \u2013 9', 23, 9),
    ('Tepat sasaran', '10 \u2013 2', 10, 2),
    ('Penguasaan bola', '54% \u2013 46%', 54, 46),
]

def build_card():
    """Kartu scene2 TANPA bar statistik (bar digambar per frame)."""
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rr(d, 60, 158, 960, 1470, 48, SHADOW)
    rr(d, 60, 150, 960, 1470, 48, CARD + (255,))
    rr(d, 410, 196, 260, 56, 28, RED + (255,))
    txt(d, W // 2, 224, 'FULL TIME', F700(36), (255, 255, 255, 255), 'mm')
    circ(d, 300, 400, 92, NAVY + (255,))
    txt(d, 300, 400, 'CHE', F800(60), (255, 255, 255, 255), 'mm')
    circ(d, 780, 400, 92, RED + (255,))
    txt(d, 780, 400, 'LIV', F800(60), (255, 255, 255, 255), 'mm')
    txt(d, W // 2, 400, '3 - 0', F800(120), NAVY + (255,), 'mm')
    txt(d, 300, 548, 'CHELSEA', F700(40), NAVY + (255,), 'ms')
    txt(d, 780, 548, 'LIVERPOOL', F700(40), NAVY + (255,), 'ms')
    d.rectangle([140, 596, 140 + 800 - 1, 596 + 3 - 1], fill=DIV + (255,))
    txt(d, 140, 660, 'PENCETAK GOL', F700(36), MUTED + (255,), 'ls')
    for i, (name, minute) in enumerate(SCORERS):
        y = 722 + i * 62
        circ(d, 156, y - 16, 9, NAVY + (255,))
        txt(d, 182, y, name, F700(48), NAVY + (255,), 'ls')
        txt(d, 940, y, minute, F800(48), RED + (255,), 'rs')
    rr(d, 140, 884, 34, 48, 6, RED + (255,))
    txt(d, 192, 908, "Barcola kartu merah 60'", F700(46), NAVY + (255,), 'lm')
    d.rectangle([140, 972, 140 + 800 - 1, 972 + 3 - 1], fill=DIV + (255,))
    txt(d, 140, 1032, 'STATISTIK \u2022 SKY SPORTS', F700(36), MUTED + (255,), 'ls')
    for i, (label, vals, vh, va) in enumerate(STATS):
        yL = 1116 + i * 130
        txt(d, 140, yL, label, F700(44), NAVY + (255,), 'ls')
        txt(d, 940, yL, vals, F700(44), NAVY + (255,), 'rs')
        rr(d, 140, 1134 + i * 130, 800, 26, 13, TRACK + (255,))
    return crop_layer(img)

def build_bars(lt):
    """Hanya bar statistik (tumbuh), di-crop ke region bar."""
    img = Image.new('RGBA', (800, 416), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (label, vals, vh, va) in enumerate(STATS):
        p = eo((lt - (0.8 + i * 0.25)) / 0.7)
        share = vh / (vh + va)
        yBar = i * 130
        wHome = 800 * share * p
        if wHome > 2:
            rr(d, 0, yBar, wHome, 26, 13, NAVY + (255,))
        wAway = 800 * (1 - share) * p
        if wAway > 2:
            rr(d, 800 * share * p, yBar, wAway, 26, 13, RED + (255,))
    return img

# ---------- render satu frame ----------
BASE_BG = build_base_bg()
BASE1 = build_base1()
PILL, PILL_OX, PILL_OY = build_pill()
BIG, BIG_OX, BIG_OY = build_bigtext()
DATE, DATE_OX, DATE_OY = build_date()
SUB1, SUB1_OX, SUB1_OY = build_subtitle('Tujuh laga semalam, Matchday 14.')
SUB2, SUB2_OX, SUB2_OY = build_subtitle('Chelsea menang 3-0 atas Liverpool.')
CARD, CARD_OX, CARD_OY = build_card()
BARS_OX, BARS_OY = 140, 1134   # posisi region bar di kanvas (relatif ke CARD: 80, 984)
# Scene2 statis tanpa bar isi (track saja): untuk frame lt>=0.5 (alpha=1, slide=0)
# per frame cukup composite bar kecil, tanpa copy+composite kartu 960x1470.
BASE2 = BASE_BG.copy()
BASE2.alpha_composite(CARD, (CARD_OX, CARD_OY))

def render(t):
    if t < 3:
        out = BASE1.copy()
        out.alpha_composite(with_alpha(PILL, eo(t / 0.35)),
                            (PILL_OX, PILL_OY + round((1 - eo(t / 0.4)) * -30)))
        pop = eo(t / 0.45)
        s = 0.94 + 0.06 * pop
        if s >= 1.0:
            big = with_alpha(BIG, pop)
            ox, oy = BIG_OX, BIG_OY
        else:
            nw, nh = max(1, round(BIG.width * s)), max(1, round(BIG.height * s))
            big = with_alpha(BIG.resize((nw, nh), Image.LANCZOS), pop)
            ox = round(540 + (BIG_OX - 540) * s)
            oy = round(990 + (BIG_OY - 990) * s)
        out.alpha_composite(big, (ox, oy))
        out.alpha_composite(with_alpha(DATE, eo((t - 0.25) / 0.4)), (DATE_OX, DATE_OY))
        out.alpha_composite(with_alpha(SUB1, eo(t / 0.3)), (SUB1_OX, SUB1_OY))
    else:
        lt = t - 3
        if lt >= 0.5:
            # alpha=1, slide=0: kartu statis sudah di BASE2, tinggal bar + subtitle
            out = BASE2.copy()
            out.alpha_composite(build_bars(lt), (BARS_OX, BARS_OY))
            out.alpha_composite(with_alpha(SUB2, eo(lt / 0.3)), (SUB2_OX, SUB2_OY))
            return out.convert('RGB')
        out = BASE_BG.copy()
        card = CARD.copy()
        card.alpha_composite(build_bars(lt), (BARS_OX - CARD_OX, BARS_OY - CARD_OY))
        slide = round((1 - eo(lt / 0.5)) * 160)
        out.alpha_composite(with_alpha(card, eo(lt / 0.35)), (CARD_OX, CARD_OY + slide))
        out.alpha_composite(with_alpha(SUB2, eo(lt / 0.3)), (SUB2_OX, SUB2_OY))
    return out.convert('RGB')

def main():
    frame_dir, spec = sys.argv[1], sys.argv[2]
    os.makedirs(frame_dir, exist_ok=True)
    import time
    t0 = time.time()
    n = 0
    for item in spec.split(','):
        name, t = item.split(':')
        img = render(float(t))
        img.save(os.path.join(frame_dir, f'{name}.png'), compress_level=1)
        n += 1
    dt = time.time() - t0
    print(f'worker: {n} frame dalam {dt:.2f}s ({n / dt:.1f} frame/dtk)')

if __name__ == '__main__':
    main()
