#!/usr/bin/env python3
"""Подготовка картинки к сайту: убирает лишние поля, приводит к нужным пропорциям и размеру.
Нужна библиотека Pillow:  pip install pillow

Примеры:
  python3 tools/prepare_image.py мой-файл.png --kind plate --out plants/urtica-dioica/images/plate-01.jpg
  python3 tools/prepare_image.py фото.jpg --kind photo --out plants/urtica-dioica/images/photo-02.jpg --focus 0.5,0.4

--kind  plate | double  -> иллюстрация: лишние белые поля убираются, формат 2:3 (книжный), до 1200x1800
        photo | detail | recipe -> фото: обрезка до 4:3 (альбомный), до 1600x1200
--focus x,y  (только для фото) центр обрезки от 0 до 1: 0.5,0.5 это середина; 0.5,0.3 выше середины.
Картинку меньше нужного размера программа НЕ растягивает. Если она меньше допустимого минимума, выводится предупреждение."""
import argparse
from pathlib import Path
from PIL import Image, ImageChops

SPEC = {"plate": (2, 3, 1200, 1800), "double": (2, 3, 1200, 1800),
        "photo": (4, 3, 1600, 1200), "detail": (4, 3, 1600, 1200), "recipe": (4, 3, 1600, 1200)}
MIN = {"plate": (800, 1200), "double": (800, 1200), "photo": (1000, 750), "detail": (1000, 750), "recipe": (1000, 750)}

def trim_white(im, thr=14):
    diff = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).convert("L").point(lambda v: 255 if v > thr else 0)
    box = diff.getbbox()
    return im.crop(box) if box else im

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"); ap.add_argument("--kind", required=True, choices=SPEC); ap.add_argument("--out", required=True)
    ap.add_argument("--focus", default="0.5,0.5"); ap.add_argument("--quality", type=int, default=85)
    a = ap.parse_args()
    rw, rh, tw, th = SPEC[a.kind]; ratio = rw / rh
    im = Image.open(a.src).convert("RGB")
    if a.kind in ("plate", "double"):
        im = trim_white(im); w, h = im.size; p = round(max(w, h) * 0.03)
        w2, h2 = w + 2 * p, h + 2 * p
        if w2 / h2 < ratio: W, H = round(h2 * ratio), h2      # шире: добавляем поля по бокам
        else: W, H = w2, round(w2 / ratio)                     # выше: добавляем поля сверху и снизу
        canvas = Image.new("RGB", (W, H), (255, 255, 255)); canvas.paste(im, ((W - w) // 2, (H - h) // 2)); im = canvas
    else:
        fx, fy = (float(v) for v in a.focus.split(","))
        w, h = im.size
        if w / h > ratio: nw, nh = round(h * ratio), h
        else: nw, nh = w, round(w / ratio)
        x = min(max(round(fx * w - nw / 2), 0), w - nw); y = min(max(round(fy * h - nh / 2), 0), h - nh)
        im = im.crop((x, y, x + nw, y + nh))
    if im.size[0] > tw: im = im.resize((tw, th), Image.LANCZOS)
    elif im.size[0] < MIN[a.kind][0]: print(f"ВНИМАНИЕ: размер {im.size[0]}x{im.size[1]} меньше допустимого минимума {MIN[a.kind][0]}x{MIN[a.kind][1]}. Найдите оригинал побольше (картинку растягивать нельзя).")
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=a.quality, optimize=True, progressive=True)
    print(f"Готово: {out}  {im.size[0]}x{im.size[1]}  {out.stat().st_size // 1024} КБ")

if __name__ == "__main__":
    main()
