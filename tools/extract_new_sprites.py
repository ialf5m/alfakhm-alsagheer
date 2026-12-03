# -*- coding: utf-8 -*-
"""بناء أصول الشخصية الجديدة من أوراق الملصقات عالية الدقة.

يقرأ الخلايا المقصوصة في build/sheet-cells (انظر inspect_sheets.py)
ويكتب walk/run/pose/face في assets/ مع محاذاة دقيقة للإطارات.
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw

from extract_sprites_v2 import align_frames

BASE = Path(__file__).resolve().parent.parent
ASSETS = BASE / 'assets'
CELLS = BASE / 'build' / 'sheet-cells'
DOWNLOADS = Path.home() / 'Downloads'
SLEEP_SRC = DOWNLOADS / 'تشيبّي فضي الشعر نائمًا بسلام.png'

# (sheet, cell) -> pose name
POSES = {
    'study': ('c', 'r03_c00'),
    'sit': ('d', 'r01_c03'),
    'phone': ('c', 'r01_c01'),
    'angry': ('e', 'r04_c07'),
    'cry': ('c', 'r03_c08'),
    'celebrate': ('d', 'r01_c02'),
    'wave': ('d', 'r03_c08'),
    'think': ('d', 'r02_c04'),
    'tired': ('d', 'r03_c03'),
    'shock': ('b', 'r01_c05'),
    'cool': ('d', 'r00_c02'),
    'laugh': ('d', 'r00_c03'),
    'hug': ('b', 'r01_c04'),
    'point': ('e', 'r04_c03'),
}

# وجه -> (sheet, cell) من صفوف الوجوه
FACES = {
    'smile': ('b', 'r02_c01'),
    'laugh': ('b', 'r02_c03'),
    'angry': ('b', 'r02_c02'),
    'surprised': ('b', 'r02_c09'),
    'think': ('b', 'r02_c04'),
    'serious': ('b', 'r02_c00'),
    'tired': ('b', 'r02_c07'),
    'wink': ('b', 'r03_c07'),
    'confused': ('b', 'r03_c04'),
    'cry': ('b', 'r02_c05'),
    'shy': ('b', 'r03_c06'),
    'dizzy': ('e', 'r03_c07'),
    'sweat': ('b', 'r03_c02'),
    'cool': ('b', 'r03_c03'),
    'sleepy': ('b', 'r02_c08'),
}


def cell(sheet, name):
    return Image.open(CELLS / sheet / (name + '.png')).convert('RGBA')


def trim(im, pad=2):
    a = im.getchannel('A')
    box = a.getbbox()
    if not box:
        return im
    x0, y0, x1, y1 = box
    return im.crop((max(0, x0 - pad), max(0, y0 - pad),
                    min(im.width, x1 + pad), min(im.height, y1 + pad)))


def save(im, name):
    im.save(ASSETS / (name + '.png'))
    return im.size


def scale_to_height(im, height):
    width = max(1, round(im.width * height / im.height))
    return im.resize((width, max(1, int(height))), Image.Resampling.LANCZOS)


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
    icon.alpha_composite(face, ((size - face.width) // 2,
                                (size - face.height) // 2 + 4))
    icon.save(ASSETS / 'icon.ico', sizes=[(16, 16), (24, 24), (32, 32),
                                          (48, 48), (64, 64), (128, 128),
                                          (256, 256)])
    icon.save(ASSETS / 'icon.png')


def main():
    saved = {'walk_count': 6, 'run_count': 3, 'poses': {}}

    body = trim(cell('b', 'r00_c01'))
    saved['body'] = save(body, 'body')

    walk = align_frames([trim(cell('b', 'r04_c%02d' % i)) for i in range(6)])
    for i, frame in enumerate(walk):
        saved['walk%d' % i] = save(frame, 'walk%d' % i)

    run = align_frames([trim(cell('b', 'r04_c%02d' % i)) for i in range(6, 9)])
    for i, frame in enumerate(run):
        saved['run%d' % i] = save(frame, 'run%d' % i)

    for name, (sheet, cname) in POSES.items():
        im = trim(cell(sheet, cname))
        saved['poses'][name] = save(im, 'pose_' + name)

    sleep = trim(Image.open(SLEEP_SRC).convert('RGBA'))
    sleep = scale_to_height(sleep, 170)
    saved['poses']['sleep'] = save(sleep, 'pose_sleep')

    for name, (sheet, cname) in FACES.items():
        face = trim(cell(sheet, cname))
        saved['face_' + name] = save(face, 'face_' + name)

    make_icon(Image.open(ASSETS / 'face_smile.png'))
    (ASSETS / 'sprites.json').write_text(
        json.dumps(saved, ensure_ascii=False, indent=2), encoding='utf-8')
    print('new sprites:', len(saved['poses']), 'poses,',
          len(walk), 'walk frames,', len(run), 'run frames,',
          len(FACES), 'faces')


if __name__ == '__main__':
    main()
