# -*- coding: utf-8 -*-
"""قص أوراق الشخصية الجديدة إلى خلايا مستقلة مع ضم المؤثرات القريبة."""
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from extract_sprites import bbox_of, label_components

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / 'build' / 'sheet-cells'
DOWNLOADS = Path.home() / 'Downloads'

SHEETS = {
    'a': 'لوحة ملصقات تشيبي بتعابير وحركات متنوعة-1.png',
    'b': 'ملصقات تشيبي لصبي فضي الشعر-2.png',
    'c': 'ملصقات تشيبي لشاب بشعر فضي-3.png',
    'd': 'ملصقات تشيبي بتعابير وحركات متنوعة-4.png',
    'e': 'ملصقات تشيبي متعددة بتعابير وحركات 北京赛车女郎-6.png',
}


def _overlap(a, b):
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    return not (ax1 < bx0 or bx1 < ax0 or ay1 < by0 or by1 < ay0)


def _expand(box, pad):
    return (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)


def components(im, min_area=5500):
    a = np.asarray(im.getchannel('A'))
    lab = label_components(a > 64)
    counts = np.bincount(lab.ravel())
    counts[0] = 0
    items = []
    for lid in np.flatnonzero(counts >= min_area):
        mask = lab == lid
        box = bbox_of(mask)
        items.append({'mask': mask, 'box': box, 'area': int(counts[lid])})
    return items


def merge_items(items):
    """ضم القطع المتقاربة (شعر/مؤثرات) إلى شخصية واحدة."""
    changed = True
    while changed:
        changed = False
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                near = _overlap(_expand(a['box'], 8), b['box'])
                small = min(a['area'], b['area']) < 2500
                close = (not _overlap(a['box'], b['box']) and small and
                         _overlap(_expand(a['box'], 55), b['box']))
                if near or close:
                    box = (min(a['box'][0], b['box'][0]),
                           min(a['box'][1], b['box'][1]),
                           max(a['box'][2], b['box'][2]),
                           max(a['box'][3], b['box'][3]))
                    items[i] = {'mask': a['mask'] | b['mask'], 'box': box,
                                'area': a['area'] + b['area']}
                    del items[j]
                    changed = True
                    break
            if changed:
                break
    return items


def rows_of(items):
    items = sorted(items, key=lambda it: (it['box'][1] + it['box'][3]) / 2)
    rows, current, last = [], [], None
    for it in items:
        cy = (it['box'][1] + it['box'][3]) / 2
        if last is not None and cy - last > 110:
            rows.append(current)
            current = []
        current.append(it)
        last = cy
    if current:
        rows.append(current)
    return [sorted(r, key=lambda it: it['box'][0]) for r in rows]


def slice_sheet(key):
    im = Image.open(DOWNLOADS / SHEETS[key]).convert('RGBA')
    items = components(im, min_area=5000)
    rows = rows_of(items)
    target = OUT / key
    target.mkdir(parents=True, exist_ok=True)
    cells = []
    for ri, row in enumerate(rows):
        for ci, it in enumerate(row):
            x0, y0, x1, y1 = it['box']
            pad = 3
            box = (max(0, x0 - pad), max(0, y0 - pad),
                   min(im.width, x1 + pad), min(im.height, y1 + pad))
            out = np.asarray(im.crop(box)).copy()
            keep = it['mask'][box[1]:box[3], box[0]:box[2]]
            out[:, :, 3] = np.where(keep, out[:, :, 3], 0)
            cell = Image.fromarray(out, 'RGBA')
            name = 'r%02d_c%02d.png' % (ri, ci)
            cell.save(target / name)
            cells.append((ri, ci, name, cell))
    return cells


def contact(key, cells, thumb_h=150, cols=10):
    pad, label_h = 10, 18
    lines = {}
    for ri, ci, name, cell in cells:
        lines.setdefault(ri, []).append((ci, cell))
    height = pad
    line_widths = []
    for ri, row in lines.items():
        line_widths.append(pad + len(row) * (thumb_h + pad))
    width = max(line_widths)
    total_rows = sum((len(row) + cols - 1) // cols for row in lines.values())
    height = pad + total_rows * (thumb_h + label_h + pad)
    sheet = Image.new('RGB', (width, height), (28, 32, 36))
    draw = ImageDraw.Draw(sheet)
    y = pad
    for ri in sorted(lines):
        row = lines[ri]
        for ci, cell in row:
            im = cell.copy()
            im.thumbnail((thumb_h, thumb_h), Image.Resampling.LANCZOS)
            x = pad + ci * (thumb_h + pad) + (thumb_h - im.width) // 2
            sheet.paste(im, (x, y + (thumb_h - im.height)), im)
            draw.text((pad + ci * (thumb_h + pad), y + thumb_h + 2),
                      '%s r%d c%d' % (key, ri, ci), fill=(160, 220, 180))
        y += thumb_h + label_h + pad
    path = OUT / ('contact-%s.png' % key)
    sheet.save(path)
    return path


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    for key in SHEETS:
        cells = slice_sheet(key)
        print(key, len(cells), 'cells ->', contact(key, cells).name)


if __name__ == '__main__':
    main()
