# Vidio Analis Bola — Renderer

Renderer infografis bola vertikal 9:16 (1080x1920, 24 fps) memakai
Python + Pillow + ffmpeg. Frame unik dirender sekali, frame statis
ditulis ulang ke pipe rawvideo supaya encode berjalan overlap.

## Tes render

Workflow **Tes Render Video Bola** di tab Actions me-render video tes
10 detik dan mengunggah hasilnya sebagai artifact `video-tes-github`.

Jalankan lokal:

```bash
pip install Pillow fonttools brotli
python make_fonts.py
python fast_pipe.py --preset veryfast --crf 14 --out out/video-tes.mp4
```

Font Baloo 2 berlisensi SIL Open Font License 1.1.
