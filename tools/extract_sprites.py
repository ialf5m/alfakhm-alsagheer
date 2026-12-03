# -*- coding: utf-8 -*-
"""استخراج صور الشخصية والأنيميشن من ورقة الشخصية الأصلية."""
import os
import sys
import json

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(BASE, 'assets')
FACE_ORDER = ['smile', 'laugh', 'angry', 'surprised', 'think',
              'serious', 'tired', 'wink', 'confused']
WALK_COUNT = 6


def load_sheet(path):
    im = Image.open(path).convert('RGBA')
    return im


def foreground_mask(im):
    a = np.asarray(im)
    if a[:, :, 3].min() < 200:
        return a[:, :, 3] > 24, False
    return a[:, :, :3].min(axis=2) < 244, True


def label_components(mask):
    H, W = mask.shape
    parent = {}
    nid = 0
    prev = []

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[ry] = rx

    for y in range(H):
        d = np.diff(np.concatenate(([0], mask[y].astype(np.int8), [0])))
        starts = np.where(d == 1)[0]
        ends = np.where(d == -1)[0]
        cur = []
        for s, e in zip(starts, ends, strict=True):
            parent[nid] = nid
            cur.append((s, e, nid))
            nid += 1
        i = j = 0
        while i < len(prev) and j < len(cur):
            ps, pe, pid = prev[i]
            cs, ce, cid = cur[j]
            if pe <= cs:
                i += 1
            elif ce <= ps:
                j += 1
            else:
                union(pid, cid)
                if pe < ce:
                    i += 1
                else:
                    j += 1
        prev = cur

    lab = np.zeros((H, W), dtype=np.int32)
    nid = 0
    prev = []
    for y in range(H):
        d = np.diff(np.concatenate(([0], mask[y].astype(np.int8), [0])))
        cur = []
        for s, e in zip(np.where(d == 1)[0], np.where(d == -1)[0], strict=True):
            lab[y, s:e] = find(nid) + 1
            cur.append((s, e, nid))
            nid += 1
        prev = cur
    return lab


def bbox_of(mask):
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def _shift(arr, dy, dx):
    out = np.roll(np.roll(arr, dy, axis=0), dx, axis=1)
    if dy > 0:
        out[:dy] = 0
    elif dy < 0:
        out[dy:] = 0
    if dx > 0:
        out[:, :dx] = 0
    elif dx < 0:
        out[:, dx:] = 0
    return out


def nearest_colors(rgb, seed):
    known = seed.copy()
    nearest = np.zeros_like(rgb)
    nearest[known] = rgb[known]
    for _ in range(6):
        if known.all():
            break
        grown = known.copy()
        colors = nearest.copy()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1),
                       (-1, -1), (-1, 1), (1, -1), (1, 1)):
            src_known = _shift(known, dy, dx)
            src_color = _shift(nearest, dy, dx)
            take = ~grown & src_known
            grown[take] = True
            colors[take] = src_color[take]
        known, nearest = grown, colors
    return nearest


def extract_rgba(im, mask, box, white_bg, pad=3):
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
    x1, y1 = min(im.width, x1 + pad), min(im.height, y1 + pad)
    src = np.asarray(im)[y0:y1, x0:x1]
    rgb = src[:, :, :3].copy()
    local = mask[y0:y1, x0:x1]
    out_a = np.zeros(local.shape, dtype=np.uint8)

    if not white_bg:
        out_a[local] = src[:, :, 3][local]
    else:
        core = np.asarray(Image.fromarray((local * 255).astype(np.uint8))
                          .filter(ImageFilter.MinFilter(3))) > 127
        expanded = np.asarray(Image.fromarray((local * 255).astype(np.uint8))
                              .filter(ImageFilter.MaxFilter(5))) > 0
        near_core = np.asarray(Image.fromarray((core * 255).astype(np.uint8))
                               .filter(ImageFilter.MaxFilter(7))) > 0
        isolated = local & ~near_core
        solid = core | isolated
        out_a[solid] = 255

        edge = expanded & ~solid
        if edge.any():
            nearest = nearest_colors(rgb, core)
            f = nearest[edge].astype(np.float32)
            c = rgb[edge].astype(np.float32)
            denom = np.maximum(255.0 - f.min(axis=1), 20.0)
            alpha = (255.0 - c.min(axis=1)) / denom
            out_a[edge] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
            rgb[edge] = nearest[edge]

    out = np.dstack((rgb, out_a))
    return trim(Image.fromarray(out, 'RGBA'))


def trim(im, pad=2):
    b = im.getbbox()
    if not b:
        return im
    x0, y0, x1, y1 = b
    return im.crop((max(0, x0 - pad), max(0, y0 - pad),
                    min(im.width, x1 + pad), min(im.height, y1 + pad)))


def align_walk_frames(frames, pad=6):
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
        x = int(round(target - center))
        y = height - frame.height - pad
        canvas.alpha_composite(frame, (x, y))
        aligned.append(canvas)
    return aligned


def make_icon(face):
    size = 256
    icon = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((4, 4, 252, 252), radius=52, fill='#0e1512',
                           outline='#22c55e', width=6)
    face = trim(face, 0)
    side = min(face.size)
    left = (face.width - side) // 2
    face = face.crop((left, 0, left + side, side))
    face.thumbnail((216, 216), Image.Resampling.LANCZOS)
    icon.alpha_composite(face, ((size - face.width) // 2,
                                (size - face.height) // 2 + 4))
    icon.save(os.path.join(ASSETS, 'icon.ico'),
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                     (64, 64), (128, 128), (256, 256)])
    icon.save(os.path.join(ASSETS, 'icon.png'))


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        BASE, 'docs', 'character-sheet-source.png')
    if not os.path.exists(src):
        raise SystemExit('ما لقيت ورقة الشخصية: %s' % src)

    im = load_sheet(src)
    mask, white_bg = foreground_mask(im)
    lab = label_components(mask)
    parts = []
    for lid in [int(v) for v in np.unique(lab) if v > 0]:
        m = lab == lid
        area = int(m.sum())
        if area < 400:
            continue
        b = bbox_of(m)
        parts.append({'id': lid, 'area': area, 'box': b,
                      'w': b[2] - b[0], 'h': b[3] - b[1]})
    parts.sort(key=lambda p: (p['box'][1], p['box'][0]))
    print('الورقة:', im.size, 'الأجزاء:', len(parts))

    body = max(parts, key=lambda p: p['h'])
    walkers = [p for p in parts if p is not body and p['h'] > body['h'] * 0.7]
    faces = [p for p in parts if p is not body and 180 <= p['h'] <= 400]
    walkers.sort(key=lambda p: p['box'][0])
    faces.sort(key=lambda p: (p['box'][1], p['box'][0]))

    top_faces = [p for p in faces if p['box'][1] < 200]
    bottom_faces = [p for p in faces if p['box'][1] >= 200]
    if len(top_faces) != 8 or not bottom_faces:
        raise SystemExit('شبكة الوجوه غير متوقعة: top=%d bottom=%d' %
                         (len(top_faces), len(bottom_faces)))
    face_parts = top_faces + [bottom_faces[-1]]

    if len(walkers) == 9:
        walkers = walkers[1:]
    walkers = walkers[:WALK_COUNT]
    if len(walkers) != WALK_COUNT:
        raise SystemExit('عدد إطارات المشي %d بدل %d' % (len(walkers), WALK_COUNT))

    os.makedirs(ASSETS, exist_ok=True)
    saved = {'walk_count': WALK_COUNT}

    body_img = extract_rgba(im, lab == body['id'], body['box'], white_bg)
    body_img.save(os.path.join(ASSETS, 'body.png'))
    saved['body'] = body_img.size
    print('body.png', body_img.size)

    walk_frames = []
    for _i, part in enumerate(walkers):
        frame = extract_rgba(im, lab == part['id'], part['box'], white_bg)
        walk_frames.append(frame)
    walk_frames = align_walk_frames(walk_frames)
    for i, frame in enumerate(walk_frames):
        frame.save(os.path.join(ASSETS, 'walk%d.png' % i))
        saved['walk%d' % i] = frame.size
        print('walk%d.png' % i, frame.size)

    for name, part in zip(FACE_ORDER, face_parts, strict=True):
        face = extract_rgba(im, lab == part['id'], part['box'], white_bg)
        face.save(os.path.join(ASSETS, 'face_%s.png' % name))
        saved['face_' + name] = face.size
        print('face_%s.png' % name, face.size)

    make_icon(Image.open(os.path.join(ASSETS, 'face_smile.png')))
    with open(os.path.join(ASSETS, 'sprites.json'), 'w', encoding='utf-8') as f:
        json.dump(saved, f, ensure_ascii=False, indent=2)
    print('تم. الملفات في', ASSETS)


if __name__ == '__main__':
    main()
