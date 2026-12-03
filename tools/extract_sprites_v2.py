# -*- coding: utf-8 -*-
"""استخراج مجموعة الشخصية الاحترافية من أوراق الوضعيات."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from extract_sprites import bbox_of, label_components

BASE = Path(__file__).resolve().parent.parent
ASSETS = BASE / 'assets'
SHEETS = BASE / 'docs' / 'sheets'

GRIDS = {
    'poses-a.png': [(0, 335, 8), (335, 585, 8), (585, 793, 8), (793, 1024, 8)],
    'poses-b.png': [(0, 260, 9), (260, 527, 7), (527, 774, 9), (774, 1024, 9)],
    'poses-c.png': [(0, 290, 11), (290, 505, 9), (505, 667, 10),
                    (667, 823, 9), (823, 1024, 9)],
    'poses-d.png': [(0, 299, 7), (299, 544, 6), (544, 772, 8), (772, 1024, 8)],
}


def crop_cell(im, row, col, rows, pad=4):
    y0, y1, cols = rows[row]
    x0 = round(im.width * col / cols)
    x1 = round(im.width * (col + 1) / cols)
    cell = im.crop((x0, y0, x1, y1))
    alpha = np.asarray(cell.getchannel('A'))
    labels = label_components(alpha > 24)
    counts = np.bincount(labels.ravel())
    counts[0] = 0
    lid = int(counts.argmax())
    mask = labels == lid
    bbox = bbox_of(mask)
    if not bbox:
        raise ValueError('Empty cell %s:%d:%d' % (im.filename, row, col))
    bx0, by0, bx1, by1 = bbox
    box = (max(0, bx0 - pad), max(0, by0 - pad),
           min(cell.width, bx1 + pad), min(cell.height, by1 + pad))
    selected = Image.fromarray((mask * 255).astype(np.uint8), 'L').filter(ImageFilter.MaxFilter(3))
    out = np.asarray(cell.crop(box)).copy()
    keep = np.asarray(selected.crop(box)) > 0
    out[:, :, 3] = np.where(keep, out[:, :, 3], 0)
    return Image.fromarray(out, 'RGBA')


def crop_components(im, y0, y1, min_area=5000, pad=4):
    strip = im.crop((0, y0, im.width, y1))
    alpha = np.asarray(strip.getchannel('A'))
    labels = label_components(alpha > 24)
    items = []
    for lid in [int(v) for v in np.unique(labels) if v > 0]:
        mask = labels == lid
        area = int(mask.sum())
        if area < min_area:
            continue
        bbox = bbox_of(mask)
        x0, by0, x1, by1 = bbox
        box = (max(0, x0 - pad), max(0, by0 - pad),
               min(strip.width, x1 + pad), min(strip.height, by1 + pad))
        selected = Image.fromarray((mask * 255).astype(np.uint8), 'L').filter(ImageFilter.MaxFilter(3))
        out = np.asarray(strip.crop(box)).copy()
        keep = np.asarray(selected.crop(box)) > 0
        out[:, :, 3] = np.where(keep, out[:, :, 3], 0)
        items.append((x0, Image.fromarray(out, 'RGBA')))
    return [item for _x, item in sorted(items, key=lambda v: v[0])]


def trim_bright_edges(im, max_trim=24):
    for _ in range(max_trim):
        a = np.asarray(im)
        right = a[:, -2:, :]
        opaque = right[:, :, 3] > 200
        if opaque.any() and (right[:, :, :3].min(axis=2)[opaque] > 235).mean() > 0.3:
            im = im.crop((0, 0, im.width - 1, im.height))
            continue
        break
    return im


def align_frames(frames, pad=6):
    centers = []
    for frame in frames:
        a = np.asarray(frame.getchannel('A'), dtype=np.float32)
        h = max(1, int(a.shape[0] * 0.55))
        cols = np.arange(a.shape[1], dtype=np.float32)
        centers.append(float((a[:h].sum(axis=0) * cols).sum() / max(1.0, a[:h].sum())))
    width = max(f.width for f in frames) + pad * 2
    height = max(f.height for f in frames) + pad * 2
    target = int(round(sum(centers) / len(centers))) + pad
    aligned = []
    for frame, center in zip(frames, centers, strict=True):
        canvas = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        canvas.alpha_composite(frame, (int(round(target - center)), height - frame.height - pad))
        aligned.append(canvas)
    return aligned


def make_icon(face):
    size = 256
    icon = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((4, 4, 252, 252), radius=52, fill='#0e1512',
                           outline='#22c55e', width=6)
    side = min(face.size)
    left = (face.width - side) // 2
    face = face.crop((left, 0, left + side, side))
    face.thumbnail((216, 216), Image.Resampling.LANCZOS)
    icon.alpha_composite(face, ((size - face.width) // 2, (size - face.height) // 2 + 4))
    icon.save(ASSETS / 'icon.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                                         (64, 64), (128, 128), (256, 256)])
    icon.save(ASSETS / 'icon.png')


def main():
    images = {name: Image.open(SHEETS / name).convert('RGBA') for name in GRIDS}
    saved = {'walk_count': 6, 'run_count': 3, 'poses': {}}

    def take(sheet, row, col):
        return crop_cell(images[sheet], row, col, GRIDS[sheet])

    body = take('poses-a.png', 0, 0)
    body.save(ASSETS / 'body.png')
    saved['body'] = body.size

    cycle = crop_components(images['poses-b.png'], 527, 774)
    walk = align_frames(cycle[:6])
    for i, frame in enumerate(walk):
        frame.save(ASSETS / ('walk%d.png' % i))
        saved['walk%d' % i] = frame.size

    run = align_frames(cycle[6:9])
    for i, frame in enumerate(run):
        frame.save(ASSETS / ('run%d.png' % i))
        saved['run%d' % i] = frame.size

    pose_map = {
        'study': ('poses-b.png', 3, 0),
        'sit': ('poses-b.png', 1, 2),
        'phone': ('poses-b.png', 1, 1),
        'sleep': ('poses-d.png', 1, 0),
        'angry': ('poses-a.png', 3, 1),
        'cry': ('poses-a.png', 3, 2),
        'celebrate': ('poses-a.png', 0, 2),
        'wave': ('poses-a.png', 3, 4),
        'think': ('poses-a.png', 0, 6),
        'tired': ('poses-b.png', 1, 0),
        'shock': ('poses-a.png', 0, 3),
        'cool': ('poses-d.png', 2, 5),
        'laugh': ('poses-b.png', 0, 1),
        'hug': ('poses-a.png', 2, 3),
        'point': ('poses-c.png', 0, 6),
        'carried': ('poses-d.png', 0, 6),
    }
    for name, (sheet, row, col) in pose_map.items():
        pose = take(sheet, row, col)
        pose.save(ASSETS / ('pose_%s.png' % name))
        saved['poses'][name] = pose.size

    face_map = {
        'smile': ('poses-c.png', 2, 0), 'laugh': ('poses-c.png', 2, 1),
        'angry': ('poses-c.png', 2, 2), 'surprised': ('poses-c.png', 2, 3),
        'think': ('poses-c.png', 2, 4), 'serious': ('poses-c.png', 2, 5),
        'tired': ('poses-c.png', 2, 6), 'wink': ('poses-c.png', 2, 7),
        'confused': ('poses-c.png', 2, 8), 'cry': ('poses-c.png', 2, 9),
        'shy': ('poses-c.png', 3, 0), 'dizzy': ('poses-c.png', 3, 2),
        'sweat': ('poses-c.png', 3, 3), 'cool': ('poses-c.png', 3, 5),
        'sleepy': ('poses-c.png', 3, 8),
    }
    for name, (sheet, row, col) in face_map.items():
        face = trim_bright_edges(take(sheet, row, col))
        face.save(ASSETS / ('face_%s.png' % name))
        saved['face_' + name] = face.size

    make_icon(Image.open(ASSETS / 'face_smile.png'))
    (ASSETS / 'sprites.json').write_text(
        json.dumps(saved, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Extracted', len(saved['poses']), 'poses,', saved['walk_count'],
          'walk frames,', saved['run_count'], 'run frames,', len(face_map), 'faces')


if __name__ == '__main__':
    main()
