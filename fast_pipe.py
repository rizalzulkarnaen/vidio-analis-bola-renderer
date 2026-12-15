#!/usr/bin/env python3
"""Fast-path renderer: PIL (port main.js) -> rawvideo pipe -> ffmpeg/libx264.
Tidak ada file frame perantara (PNG save 56ms/frame adalah bottleneck lama);
frame unik di-render sekali, lalu byte-nya ditulis ulang sebanyak durasinya
(static stretch = tulis ulang byte yang sama, tanpa re-render).

Usage: python3 fast_pipe.py [--preset veryfast] [--crf 14] [--out out/video-fast.mp4]
"""
import sys, os, time, subprocess, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec = importlib.util.spec_from_file_location('fast_pil', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fast_pil.py'))
fp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fp)

ap = argparse.ArgumentParser()
ap.add_argument('--preset', default='veryfast')
ap.add_argument('--crf', default='14')
ap.add_argument('--tune', default='')
ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out', 'video-fast.mp4'))
args = ap.parse_args()

FPS = 24
jobs = []
for f in range(0, 16):
    jobs.append((f'f{f:03d}', f / FPS, 1))
jobs.append(('s1', 1.5, 56))
for f in range(72, 126):
    jobs.append((f'f{f:03d}', f / FPS, 1))
jobs.append(('s2', 7.0, 114))
TOTAL = sum(d for _, _, d in jobs)
assert TOTAL == 240, TOTAL

t0 = time.time()
ff_cmd = [
    'ffmpeg', '-y', '-loglevel', 'error',
    '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x1920', '-r', str(FPS), '-i', '-',
    '-an', '-c:v', 'libx264', '-preset', args.preset, '-crf', args.crf,
]
if args.tune:
    ff_cmd += ['-tune', args.tune]
ff_cmd += ['-pix_fmt', 'yuv420p', '-movflags', '+faststart', args.out]
ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, bufsize=64 * 1024 * 1024)

# Producer thread: render frame unik ke queue (max 4 frame ~25MB) supaya render
# dan encode ffmpeg berjalan overlap, bukan serial lewat pipe.
import queue, threading
q = queue.Queue(maxsize=4)
render_stat = {'t': 0.0, 'n': 0}
def producer():
    for name, t, dur in jobs:
        tr = time.time()
        img = fp.render(t)
        data = img.tobytes()
        render_stat['t'] += time.time() - tr
        render_stat['n'] += 1
        q.put((data, dur))
    q.put(None)

th = threading.Thread(target=producer, daemon=True)
th.start()
t_write = 0.0
while True:
    item = q.get()
    if item is None:
        break
    data, dur = item
    tw = time.time()
    for _ in range(dur):
        ff.stdin.write(data)
    t_write += time.time() - tw
th.join()
ff.stdin.close()
t_enc0 = time.time()
rc = ff.wait()
t_enc_wait = time.time() - t_enc0
total = time.time() - t0
if rc != 0:
    print('ffmpeg gagal, rc=', rc, file=sys.stderr)
    sys.exit(1)
size = os.path.getsize(args.out)
print(f'[fast-pipe] preset={args.preset} crf={args.crf}')
print(f'[fast-pipe] render {render_stat["n"]} frame unik (thread): {render_stat["t"]:.2f}s')
print(f'[fast-pipe] tulis {TOTAL} frame ke pipe: {t_write:.2f}s (overlap dengan encode)')
print(f'[fast-pipe] tunggu ffmpeg selesai: {t_enc_wait:.2f}s')
print(f'[fast-pipe] TOTAL: {total:.2f}s -> {args.out} ({size} byte, {TOTAL} frame)')
