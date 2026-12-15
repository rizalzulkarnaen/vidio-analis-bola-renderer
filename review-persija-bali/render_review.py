#!/usr/bin/env python3
"""Render REVIEW pasca-laga Real Betis vs Como 1907, UCL Matchday 6 (TANPA SUARA).
Gaya Coretan Bola, 9:16, GRAFIK bukan kartu teks, teks layar maks 6 kata.
Fast-path PIL: kartu statis 1080x1920, 24fps, pipe rawvideo -> ffmpeg/libx264.
Data terverifikasi di naskah-review.md. Statistik dari Sofascore (sumber tunggal).
Prediksi Rizal 1-1 atau 2-1 -> arah imbang KENA, skor pas MELESET.
Klasemen: Como ke-4, Betis ke-5, sama-sama 13 poin.
Usage: python3 render_review.py [--out out/vidio-analis-bola-barca-city-review.mp4]
"""
import os, sys, time, subprocess, argparse, threading, queue
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
LOGOS = os.path.join(HERE, 'logos')
W, H = 1080, 1920
CREAM = (247, 241, 229); NAVY = (28, 43, 90); RED = (217, 43, 43)
MUTED = (138, 130, 114); CARD = (255, 255, 255)
DIV = (233, 225, 207); SHADOW = (28, 43, 90, 26); GREEN = (46, 139, 87)
FONT_DIR = os.environ.get('FONT_DIR', os.path.join(os.path.dirname(HERE), 'fonts'))

F700 = lambda s: ImageFont.truetype(f'{FONT_DIR}/Baloo2-700.ttf', s)
F800 = lambda s: ImageFont.truetype(f'{FONT_DIR}/Baloo2-800.ttf', s)

def rr(d, x, y, w, h, r, fill):
    d.rounded_rectangle([x, y, x + w - 1, y + h - 1], radius=r, fill=fill)
def circ(d, cx, cy, r, fill):
    d.ellipse([cx - r, cy - r, cx + r - 1, cy + r - 1], fill=fill)
def txt(d, x, y, s, font, fill, anchor):
    if len(anchor) == 2 and anchor[1] == 'm':
        y = y - round(0.105 * font.size)
    d.text((x, y), s, font=font, fill=fill, anchor=anchor)

def text_spaced(d, xc, y, s, font, fill, spacing=8):
    widths = [font.getlength(ch) for ch in s]
    total = sum(widths) + spacing * len(s)
    x = xc - total / 2
    for ch, w in zip(s, widths):
        d.text((x, y), ch, font=font, fill=fill, anchor='ls')
        x += w + spacing

def wrap(text, font, max_w):
    lines, cur = [], ''
    for word in text.split(' '):
        trial = (cur + ' ' + word).strip()
        if font.getlength(trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur); cur = word
    if cur:
        lines.append(cur)
    return lines

# ---------- logo dalam badge lingkaran ----------
_logo_cache = {}
def logo_circle(diam, path):
    key = (diam, path)
    if key in _logo_cache:
        return _logo_cache[key]
    img = Image.new('RGBA', (diam, diam), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    circ(d, diam // 2, diam // 2, diam // 2, (255, 255, 255, 255))
    d.ellipse([2, 2, diam - 3, diam - 3], outline=NAVY + (255,), width=6)
    logo = Image.open(path).convert('RGBA')
    inner = int(diam * 0.78)
    logo.thumbnail((inner, inner), Image.LANCZOS)
    img.alpha_composite(logo, ((diam - logo.width) // 2, (diam - logo.height) // 2))
    _logo_cache[key] = img
    return img

BETIS = os.path.join(LOGOS, 'persija-jakarta.png')  # PERSIJA
COMO = os.path.join(LOGOS, 'bali-united.png')  # BALI UNITED

# ---------- latar dasar ----------
def build_bg():
    img = Image.new('RGBA', (W, H), CREAM + (255,))
    d = ImageDraw.Draw(img)
    text_spaced(d, W // 2, 96, 'VIDIO ANALIS BOLA', F700(34), NAVY + (255,))
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.ellipse([930 - 150, 260 - 150, 930 + 150 - 1, 260 + 150 - 1], fill=(28, 43, 90, 13))
    od.ellipse([120 - 180, 1560 - 180, 120 + 180 - 1, 1560 + 180 - 1], fill=(28, 43, 90, 13))
    img.alpha_composite(ov)
    return img

BG = build_bg()

def card_frame():
    img = BG.copy()
    d = ImageDraw.Draw(img)
    rr(d, 60, 218, 960, 1470, 48, SHADOW)
    rr(d, 60, 210, 960, 1470, 48, CARD + (255,))
    return img, d

def header_pill(img, d, label, y=280):
    w = int(F700(36).getlength(label)) + 72
    x = (W - w) // 2
    rr(d, x, y, w, 64, 32, RED + (255,))
    txt(d, W // 2, y + 32, label, F700(36), (255, 255, 255, 255), 'mm')
    return y + 64

def page_no(img, d, idx, total):
    txt(d, W // 2, 1790, f'{idx} / {total}', F700(34), MUTED + (255,), 'mm')

def fit_font(text, start_size, max_w, weight=800):
    """Turunkan ukuran font sampai teks muat dalam max_w (hindari teks terpotong)."""
    fn = F800 if weight == 800 else F700
    for fs in range(start_size, 20, -2):
        font = fn(fs)
        if font.getlength(text) <= max_w:
            return font
    return fn(20)

def chip(d, cx, y, label, fill, fg=(255, 255, 255, 255), size=40):
    w = int(F700(size).getlength(label)) + 64
    rr(d, cx - w // 2, y, w, 72, 36, fill)
    txt(d, cx, y + 36, label, F700(size), fg, 'mm')

# ---------- kartu khusus ----------
def title_card(idx, total):
    img, d = card_frame()
    header_pill(img, d, 'BRI SUPER LEAGUE \u2022 PEKAN 14')
    txt(d, W // 2, 560, 'REVIEW', F800(150), NAVY + (255,), 'ma')
    txt(d, W // 2, 740, 'TANPA PREDIKSI', F800(88), RED + (255,), 'ma')
    d.rectangle([140, 860, 940, 863], fill=DIV + (255,))
    txt(d, W // 2, 960, 'PERSIJA VS BALI', F800(100), NAVY + (255,), 'ma')
    txt(d, W // 2, 1120, 'SABTU, 12 DESEMBER 2026', F700(52), NAVY + (255,), 'ma')
    txt(d, W // 2, 1240, '3-0 UNTUK PERSIJA', F800(72), RED + (255,), 'ma')
    rr(d, 330, 1420, 420, 16, 8, RED + (255,))
    page_no(img, d, idx, total)
    return img.convert('RGB')

def rekap_card(idx, total):
    img, d = card_frame()
    header_pill(img, d, 'HASIL & TEBAKAN')
    # satu baris laga
    y = 430
    rr(d, 110, y, 860, 260, 32, (247, 241, 229, 255))
    img.alpha_composite(logo_circle(120, BETIS), (150, y + 30))
    img.alpha_composite(logo_circle(120, COMO), (430, y + 30))
    txt(d, 210, y + 175, 'PERSIJA', fit_font('PERSIJA', 38, 190), NAVY + (255,), 'ma')
    txt(d, 490, y + 175, 'BALI UTD', fit_font('BALI UTD', 38, 190), NAVY + (255,), 'ma')
    txt(d, 350, y + 92, 'VS', F800(40), RED + (255,), 'mm')
    txt(d, 700, y + 62, '3 \u2013 0', F800(96), NAVY + (255,), 'ma')
    w = int(F700(34).getlength('TALLY TETAP')) + 48
    rr(d, 700 - w // 2, y + 188, w, 54, 27, NAVY + (255,))
    txt(d, 700, y + 215, 'TALLY TETAP', F700(32), (255, 255, 255, 255), 'mm')
    # tally
    txt(d, W // 2, 790, 'ARAH BENAR', F700(44), MUTED + (255,), 'ma')
    txt(d, W // 2, 930, '2 / 5', F800(130), NAVY + (255,), 'mm')
    d.rectangle([240, 1060, 840, 1063], fill=DIV + (255,))
    txt(d, W // 2, 1120, 'SKOR PAS', F700(44), MUTED + (255,), 'ma')
    txt(d, W // 2, 1260, '1 / 5', F800(130), RED + (255,), 'mm')
    d.rectangle([240, 1390, 840, 1393], fill=DIV + (255,))
    txt(d, W // 2, 1480, 'LAGA INI TANPA PREDIKSI', F800(64), NAVY + (255,), 'ma')
    txt(d, W // 2, 1570, 'TALLY TIDAK BERUBAH', F800(64), NAVY + (255,), 'ma')
    page_no(img, d, idx, total)
    return img.convert('RGB')

def match_header(idx, total, home, away, hs, aws, score, pred,
                 stadium, extra=None, chip_label='SKOR PAS', chip_fill=GREEN):
    img, d = card_frame()
    header_pill(img, d, 'REVIEW LAGA')
    img.alpha_composite(logo_circle(260, home), (150, 430))
    img.alpha_composite(logo_circle(260, away), (670, 430))
    txt(d, W // 2, 560, 'VS', F800(60), RED + (255,), 'mm')
    txt(d, 280, 730, hs, F800(46), NAVY + (255,), 'ma')
    txt(d, 800, 730, aws, F800(46), NAVY + (255,), 'ma')
    txt(d, W // 2, 930, score, F800(250), NAVY + (255,), 'mm')
    rr(d, 330, 1090, 420, 16, 8, RED + (255,))
    txt(d, W // 2, 1180, f'TEBAKAN {pred}', F700(52), NAVY + (255,), 'ma')
    chip(d, W // 2, 1280, chip_label, chip_fill + (255,))
    txt(d, W // 2, 1440, stadium, F700(44), MUTED + (255,), 'ma')
    if extra:
        txt(d, W // 2, 1520, extra, F700(44), MUTED + (255,), 'ma')
    page_no(img, d, idx, total)
    return img.convert('RGB')

def timeline_card(idx, total, header, events):
    """events: list of (minute, name, sub, score, kind) kind: 'gol'|'batal'|'gagal'"""
    img, d = card_frame()
    header_pill(img, d, header)
    d.line([270, 470, 270, 1560], fill=DIV + (255,), width=8)
    ys = [560, 900, 1240]
    for (minute, name, sub, score, kind), y in zip(events, ys):
        col = RED if kind in ('gol', 'gagal') else NAVY
        circ(d, 270, y + 40, 26, col + (255,))
        if kind != 'gol':
            d.line([270 - 11, y + 29, 270 + 11, y + 51], fill=(255, 255, 255, 255), width=7)
            d.line([270 - 11, y + 51, 270 + 11, y + 29], fill=(255, 255, 255, 255), width=7)
        txt(d, 235, y, minute, fit_font(minute, 72, 150), NAVY + (255,), 'ra')
        txt(d, 330, y, name, F800(52), NAVY + (255,), 'ls')
        txt(d, 330, y + 72, sub, fit_font(sub, 40, 480, 700), MUTED + (255,), 'ls')
        if score:
            w = int(F800(56).getlength(score)) + 44
            rr(d, 940 - w, y + 8, w, 84, 20, NAVY + (255,))
            txt(d, 940 - w // 2, y + 50, score, F800(56), (255, 255, 255, 255), 'mm')
        if kind == 'batal':
            txt(d, 330, y + 132, 'DIANULIR VAR', F800(40), RED + (255,), 'ls')
        if kind == 'var':
            txt(d, 330, y + 132, 'VAR: JADI KUNING', F800(40), RED + (255,), 'ls')
        if kind == 'gagal':
            txt(d, 330, y + 132, 'GAGAL', F800(40), RED + (255,), 'ls')
    page_no(img, d, idx, total)
    return img.convert('RGB')

def stats_card(idx, total, home, away, hs, aws, rows, source='SUMBER: SKY SPORTS'):
    """rows: list of (label, a_str, b_str, a_num, b_num) — bar navy vs merah."""
    img, d = card_frame()
    header_pill(img, d, 'STATISTIK LAGA')
    img.alpha_composite(logo_circle(140, home), (190, 400))
    img.alpha_composite(logo_circle(140, away), (750, 400))
    txt(d, 260, 575, hs, F800(42), NAVY + (255,), 'ma')
    txt(d, 820, 575, aws, F800(42), NAVY + (255,), 'ma')
    txt(d, W // 2, 470, 'VS', F800(46), RED + (255,), 'mm')
    d.rectangle([140, 640, 940, 643], fill=DIV + (255,))
    y = 680
    for label, a_s, b_s, a, b in rows:
        txt(d, 140, y, label, F700(36), MUTED + (255,), 'ls')
        txt(d, 140, y + 46, a_s, F800(56), NAVY + (255,), 'ls')
        txt(d, 940, y + 46, b_s, F800(56), RED + (255,), 'rs')
        tot = a + b
        wA = int(800 * a / tot) if tot else 0; wB = 800 - wA
        if wA > 0:
            rr(d, 140, y + 104, wA, 22, 11, NAVY + (255,))
        if wB > 0:
            rr(d, 140 + wA, y + 104, wB, 22, 11, RED + (255,))
        y += 175
    txt(d, W // 2, 1600, source, F700(34), MUTED + (255,), 'ma')
    page_no(img, d, idx, total)
    return img.convert('RGB')

def bintang_card(idx, total, home, name, lines):
    img, d = card_frame()
    header_pill(img, d, 'BINTANG LAGA')
    img.alpha_composite(logo_circle(200, home), (440, 420))
    txt(d, W // 2, 680, name, fit_font(name, 84, 860), NAVY + (255,), 'ma')
    rr(d, 330, 840, 420, 16, 8, RED + (255,))
    y = 930
    for ln in lines:
        txt(d, W // 2, y, ln, F700(56), NAVY + (255,), 'ma')
        y += 90
    page_no(img, d, idx, total)
    return img.convert('RGB')

def kenapa_card(idx, total, header, rows):
    """rows: list of (text, tag) — teks maks 6 kata."""
    img, d = card_frame()
    header_pill(img, d, header)
    y = 480
    for i, (text, tag) in enumerate(rows, 1):
        rr(d, 110, y, 860, 240, 32, (247, 241, 229, 255))
        circ(d, 200, y + 120, 52, NAVY + (255,))
        txt(d, 200, y + 120, str(i), F800(64), (255, 255, 255, 255), 'mm')
        txt(d, 280, y + 78, text, fit_font(text, 52, 690), NAVY + (255,), 'ls')
        txt(d, 280, y + 158, tag, F700(40), RED + (255,), 'ls')
        y += 300
    page_no(img, d, idx, total)
    return img.convert('RGB')

def klasemen_card(idx, total):
    img, d = card_frame()
    header_pill(img, d, 'KLASEMEN SEMENTARA')
    txt(d, W // 2, 560, 'PERSIJA PUNCAK SEMENTARA', fit_font('PERSIJA PUNCAK SEMENTARA', 76, 860), NAVY + (255,), 'ma')
    txt(d, W // 2, 780, '29 POIN', F800(180), NAVY + (255,), 'mm')
    txt(d, W // 2, 980, 'PERSITA & DEWA: 27', F700(48), NAVY + (255,), 'ma')
    d.rectangle([240, 1080, 840, 1083], fill=DIV + (255,))
    txt(d, W // 2, 1200, 'MADURA UNITED: 24', F800(72), RED + (255,), 'ma')
    txt(d, W // 2, 1330, 'BALI KE-5 \u2022 23 POIN', F700(48), MUTED + (255,), 'ma')
    txt(d, W // 2, 1420, 'PERSITA-DEWA MAIN MINGGU', F700(44), MUTED + (255,), 'ma')
    page_no(img, d, idx, total)
    return img.convert('RGB')

def cta_card(idx, total):
    img, d = card_frame()
    header_pill(img, d, 'PREDIKSIMU?')
    txt(d, W // 2, 560, 'TEBAKANMU', F800(120), NAVY + (255,), 'ma')
    txt(d, W // 2, 700, 'KENA BERAPA?', F800(120), RED + (255,), 'ma')
    d.rectangle([240, 840, 840, 843], fill=DIV + (255,))
    txt(d, W // 2, 960, 'TULIS DI KOMENTAR', F800(76), NAVY + (255,), 'ma')
    txt(d, W // 2, 1120, 'TALLY CHANNEL:', F700(48), MUTED + (255,), 'ma')
    txt(d, W // 2, 1220, 'ARAH 2/5', F800(72), NAVY + (255,), 'ma')
    txt(d, W // 2, 1330, 'SKOR PAS 1/5', F700(52), RED + (255,), 'ma')
    rr(d, 330, 1420, 420, 16, 8, RED + (255,))
    page_no(img, d, idx, total)
    return img.convert('RGB')

# ---------- daftar kartu ----------
CARDS = [
    ('title', 6),
    ('rekap', 12),
    ('header', 7),
    ('timeline', 12),
    ('stats', 11),
    ('bintang', 7),
    ('kenapa', 12),
    ('klasemen', 9),
    ('cta', 8),
]

FPS = 24

def render_all():
    total = len(CARDS)
    frames = []
    for i, spec in enumerate(CARDS, 1):
        kind, dur = spec
        if kind == 'title':
            img = title_card(i, total)
        elif kind == 'rekap':
            img = rekap_card(i, total)
        elif kind == 'header':
            img = match_header(i, total, BETIS, COMO, 'PERSIJA', 'BALI UNITED',
                               '3 \u2013 0', 'TIDAK ADA', 'JAKARTA INTERNATIONAL STADIUM',
                               extra='HT 0-0', chip_label='TANPA PREDIKSI', chip_fill=NAVY)
        elif kind == 'timeline':
            img = timeline_card(i, total, 'MOMEN GOL', [
                ("53'", 'JEREMEJEFF', 'ASSIST KWON CHANG-HOON', '1-0', 'gol'),
                ("76'", 'KOLINGER', 'SUNDULAN \u2022 ASSIST FABIO', '2-0', 'gol'),
                ("90+8'", 'JEREMEJEFF', 'ASSIST FAJAR FATHURRAHMAN', '3-0', 'gol'),
            ])
        elif kind == 'stats':
            img = stats_card(i, total, BETIS, COMO, 'PERSIJA', 'BALI UTD', [
                ('PENGUASAAN BOLA', '50%', '50%', 50, 50),
                ('TEMBAKAN', '15', '8', 15, 8),
                ('TEPAT SASARAN', '8', '4', 8, 4),
                ('PELANGGARAN', '13', '5', 13, 5),
                ('OFFSIDE', '1', '3', 1, 3),
            ], source='SUMBER: BOLA.NET \u2022 XG: DATA TIDAK ADA')
        elif kind == 'bintang':
            img = bintang_card(i, total, BETIS, 'JEREMEJEFF', [
                'MASUK MENIT 46',
                '2 GOL \u2022 PEMAIN PENGGANTI',
                "GOL 53' & 90+8'",
            ])
        elif kind == 'kenapa':
            img = kenapa_card(i, total, 'KUNCI KEMENANGAN', [
                ('PENGGANTI JADI PEMBEDA', 'JEREMEJEFF CETAK 2 GOL'),
                ('SUNDULAN BOLA MATI', "KOLINGER MENIT 76'"),
                ('BALI GAGAL CETAK GOL', '4 TEPAT SASARAN \u2022 NADEO SIGAP'),
            ])
        elif kind == 'klasemen':
            img = klasemen_card(i, total)
        elif kind == 'cta':
            img = cta_card(i, total)
        else:
            raise ValueError(kind)
        frames.append((img.tobytes(), dur * FPS))
        print(f'kartu {i}/{total}: {kind} {dur} dtk', flush=True)
    return frames

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--preset', default='veryfast')
    ap.add_argument('--crf', default='14')
    ap.add_argument('--out', default=os.path.join(HERE, 'out', 'vidio-analis-bola-persija-bali-review.mp4'))
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    t0 = time.time()
    frames = render_all()
    total_frames = sum(d for _, d in frames)
    print(f'render {len(frames)} kartu unik: {time.time()-t0:.1f}s, total {total_frames} frame = {total_frames/FPS:.1f} dtk', flush=True)
    ff_cmd = ['ffmpeg', '-y', '-loglevel', 'error',
              '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x1920', '-r', str(FPS), '-i', '-',
              '-an', '-c:v', 'libx264', '-preset', args.preset, '-crf', args.crf,
              '-pix_fmt', 'yuv420p', '-movflags', '+faststart', args.out]
    ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, bufsize=64 * 1024 * 1024)
    q = queue.Queue(maxsize=4)
    def producer():
        for data, dur in frames:
            q.put((data, dur))
        q.put(None)
    th = threading.Thread(target=producer, daemon=True)
    th.start()
    while True:
        item = q.get()
        if item is None:
            break
        data, dur = item
        for _ in range(dur):
            ff.stdin.write(data)
    th.join()
    ff.stdin.close()
    rc = ff.wait()
    if rc != 0:
        print('ffmpeg gagal, rc=', rc, file=sys.stderr); sys.exit(1)
    size = os.path.getsize(args.out)
    print(f'DONE {time.time()-t0:.1f}s -> {args.out} ({size} byte, {total_frames} frame, {total_frames/FPS:.1f} dtk)')

if __name__ == '__main__':
    main()
