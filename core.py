# -*- coding: utf-8 -*-
"""أساسيات مشتركة: المسارات، الإصدار، السجل، والألوان."""
import os
import sys
import datetime

APP_NAME = 'الفخم الصغير'
APP_NAME_EN = 'Alfakhm AlSagheer'
APP_ID = 'AlfakhmAlSagheer'
VERSION = '4.7.1'
DEV = 'Alf5mDev'
WALK_COUNT = 26
WALK_CYCLE_SECONDS = 1.04

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, 'assets')
if getattr(sys, 'frozen', False):
    DATA_DIR = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')),
                            APP_ID)
    os.makedirs(DATA_DIR, exist_ok=True)
else:
    DATA_DIR = BASE

LOG_PATH = os.path.join(DATA_DIR, 'error.log')
LOG_MAX = 512 * 1024

# لوحة زمردية مع درجات فضية للنصوص والحدود.
KEY = '#010203'
BG, BG2, BG3 = '#0b1210', '#121c19', '#1a2924'
GREEN, GREEN_L, GREEN_D = '#12a875', '#58d6a5', '#0d7350'
AMBER, RED = '#f0c674', '#ef8585'
TXT, MUTED, BORDER = '#edf4f1', '#a3b2ac', '#2b4039'
SILVER = '#c7d2ce'
FONT = 'Segoe UI'

# مسارات الملفات
SETTINGS_PATH = os.path.join(DATA_DIR, 'settings.json')
STATS_PATH = os.path.join(DATA_DIR, 'stats.json')
SESSIONS_PATH = os.path.join(DATA_DIR, 'sessions.jsonl')
HISTORY_PATH = os.path.join(DATA_DIR, 'chat_history.json')
ERROR_PATH = os.path.join(DATA_DIR, 'error.log')


def _rotate(path, limit=LOG_MAX):
    try:
        if os.path.exists(path) and os.path.getsize(path) > limit:
            old = path + '.1'
            try:
                if os.path.exists(old):
                    os.remove(old)
            except OSError:
                pass
            os.replace(path, old)
    except OSError:
        pass


def log_error(msg):
    """يسجل الخطأ في error.log مع تدوير الملف حتى لا يكبر بلا حد."""
    try:
        _rotate(ERROR_PATH)
        with open(ERROR_PATH, 'a', encoding='utf-8') as f:
            f.write(datetime.datetime.now().isoformat(timespec='seconds') + '\n')
            f.write((msg or '').rstrip() + '\n\n')
    except Exception:
        pass


def log_info(msg):
    try:
        _rotate(ERROR_PATH)
        with open(ERROR_PATH, 'a', encoding='utf-8') as f:
            f.write(datetime.datetime.now().isoformat(timespec='seconds') +
                    ' [INFO] ' + str(msg) + '\n')
    except Exception:
        pass


def fatal(msg, title=APP_NAME):
    log_error(msg)
    if os.name == 'nt':
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, title, 0x10)
        except Exception:
            pass
    sys.exit(1)


def ensure_assets():
    """يتأكد من وجود الصور الأساسية، ويرجع قائمة الناقص."""
    need = ['body.png'] + ['walk%d.png' % i for i in range(WALK_COUNT)] + \
           ['pose_study.png', 'pose_sit.png', 'pose_sleep.png', 'pose_angry.png',
            'pose_carried.png'] + \
           ['face_%s.png' % f for f in
            ('smile', 'laugh', 'angry', 'surprised', 'think',
             'serious', 'tired', 'wink', 'confused')]
    need += ['sheet_a%02d.png' % i for i in range(1, 29)]
    return [n for n in need if not os.path.exists(os.path.join(ASSETS, n))]
