# -*- coding: utf-8 -*-
"""عقل الفخم الصغير: فهم الأوامر + الإعدادات + الإحصائيات (بدون واجهة)."""
import os
import re
import json
import datetime
import threading

import core

_LOCK = threading.RLock()


# ---------------------------------------------------------------- نصوص
def norm(s):
    s = (s or '').lower()
    s = re.sub('[\u064B-\u0652\u0640]', '', s)
    for a, b in (('أ', 'ا'), ('إ', 'ا'), ('آ', 'ا'), ('ى', 'ي'),
                 ('ة', 'ه'), ('ؤ', 'و'), ('ئ', 'ي')):
        s = s.replace(a, b)
    return s.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789'))


def key(s):
    return re.sub(r'[^0-9a-z\u0621-\u064a]+', '', norm(s))


def W(*words):
    return tuple(norm(w) for w in words)


def has(t, words):
    return any(w in t for w in words)


# ---------------------------------------------------------------- الإعدادات
DEFAULT_SETTINGS = {
    "version": 6,
    # المذاكرة
    "pomodoro_minutes": 25,
    "break_minutes": 5,
    "long_break_minutes": 15,
    "sessions_before_long_break": 4,
    "daily_goal_minutes": 90,
    "weekly_goal_minutes": 450,
    # التنبيهات
    "nag_enabled": True,
    "nag_cooldown_seconds": 10,
    "strict_mode": True,
    "reminders_sound": True,
    "quiet_hours": {"enabled": False, "start": "23:00", "end": "06:00"},
    # المراقبة
    "monitor_enabled": True,
    "distract_exes": [
        "steam.exe", "epicgameslauncher.exe", "robloxplayerbeta.exe",
        "valorant.exe", "fortniteclient-win64-shipping.exe",
        "leagueclient.exe", "genshinimpact.exe", "tiktok.exe", "netflix.exe"
    ],
    "distract_words": ["youtube", "tiktok", "netflix", "instagram", "instagram.com",
                       "facebook", "twitch", "shahid", "snapchat",
                       "reels", "shorts", "twitter", "x.com", "reddit",
                       "يوتيوب", "انستقرام", "تيك توك", "فيسبوك",
                       "نتفليكس", "شاهد", "تويتر", "ديسكورد"],
    "browsers": ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe",
                 "opera.exe", "opera_gx.exe", "vivaldi.exe"],
    "fullscreen_game_exes": [
        "robloxplayerbeta.exe", "valorant-win64-shipping.exe", "valorant.exe",
        "fortniteclient-win64-shipping.exe", "league of legends.exe",
        "genshinimpact.exe", "yuanshen.exe", "minecraft.exe", "javaw.exe",
        "cs2.exe", "csgo.exe", "dota2.exe", "r5apex.exe", "overwatch.exe",
        "tslgame.exe", "rainbowsix.exe", "gta5.exe", "rocketleague.exe",
        "eldenring.exe", "baldursgate3.exe", "cod.exe"
    ],
    "allowed_exes": ["explorer.exe", "code.exe", "idea64.exe", "pycharm64.exe",
                     "python.exe", "pythonw.exe", "windowsterminal.exe",
                     "focustodo.exe", "focus to-do.exe", "winword.exe",
                     "powerpnt.exe", "excel.exe", "notepad.exe", "qoder.exe",
                     "searchui.exe", "shellexperiencehost.exe",
                     "applicationframehost.exe"],
    "custom_commands": {
        "مثال": "C:\\Windows\\System32\\notepad.exe"
    },
    # سطح المكتب
    "startup_enabled": False,
    "pet_scale": 1.0,
    "pet_sleep_minutes": 10,
    "pet_position": None,
    "always_on_top": True,
    "hide_on_fullscreen": True,
    # الذكاء الاصطناعي (اختياري)
    # الذكاء الاصطناعي المحلي (بدون إنترنت وبدون مفتاح API)
    "ai_provider": "local",
    "ai_enabled": True,
    "ai_engine": "auto",
    "ai_model_key": "qwen3.5-4b",
    "ai_model_path": "",
    "ai_base_url": "http://127.0.0.1:11434/v1",
    "ai_model": "qwen2.5:3b",
    "ai_api_key": "",
    "ai_key_protected": False,
    "ai_temperature": 0.5,
    # عام
    "first_run": True,
}


def load_json(path, default):
    with _LOCK:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return default


def save_json(path, data):
    """كتابة ذرية: نكتب لملف مؤقت ثم نستبدل حتى لا يتلف الملف عند الانقطاع."""
    with _LOCK:
        tmp = path + '.tmp'
        try:
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
            return True
        except Exception as e:
            core.log_error('save_json(%s): %s' % (path, e))
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            return False


def _bounded_int(value, default, lo, hi):
    try:
        value = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, value))


def _as_bool(value, default=False):
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'on', 'نعم')
    return bool(value) if value is not None else default


def _clean_list(value):
    if not isinstance(value, (list, tuple)):
        return []
    out = []
    for item in value:
        item = str(item).strip().lower()
        if item and item not in out:
            out.append(item)
    return out


def _valid_time(value):
    try:
        h, m = [int(x) for x in str(value).split(':')]
        return 0 <= h <= 23 and 0 <= m <= 59
    except Exception:
        return False


def _is_local_url(value):
    """يقبل فقط عناوين الجهاز نفسه — لا خدمات سحابية."""
    import urllib.parse
    try:
        p = urllib.parse.urlparse(str(value or '').strip())
    except ValueError:
        return False
    if p.scheme not in ('http', 'https'):
        return False
    host = (p.hostname or '').lower()
    return host in ('127.0.0.1', 'localhost', '::1') or host.endswith('.localhost')


def normalize_settings(settings):
    merged = json.loads(json.dumps(DEFAULT_SETTINGS))
    if isinstance(settings, dict):
        merged.update(settings)
    for key, lo, hi in (
        ('pomodoro_minutes', 1, 180), ('break_minutes', 1, 60),
        ('long_break_minutes', 1, 120), ('sessions_before_long_break', 1, 12),
        ('daily_goal_minutes', 5, 720), ('weekly_goal_minutes', 30, 5000),
        ('nag_cooldown_seconds', 5, 1800), ('pet_sleep_minutes', 1, 240),
    ):
        merged[key] = _bounded_int(merged.get(key), DEFAULT_SETTINGS[key], lo, hi)
    for key in ('nag_enabled', 'strict_mode', 'reminders_sound', 'monitor_enabled',
                'startup_enabled', 'always_on_top', 'hide_on_fullscreen',
                'ai_enabled', 'ai_key_protected', 'first_run'):
        merged[key] = _as_bool(merged.get(key), DEFAULT_SETTINGS[key])
    for key in ('distract_exes', 'distract_words', 'browsers', 'allowed_exes',
                'fullscreen_game_exes'):
        raw = merged.get(key, DEFAULT_SETTINGS[key])
        merged[key] = (_clean_list(raw) if isinstance(raw, (list, tuple))
                       else list(DEFAULT_SETTINGS[key]))
    try:
        merged['pet_scale'] = max(0.5, min(1.8, float(merged.get('pet_scale', 1.0))))
    except (TypeError, ValueError):
        merged['pet_scale'] = 1.0
    try:
        merged['ai_temperature'] = max(0.1, min(1.5, float(merged.get('ai_temperature', 0.5))))
    except (TypeError, ValueError):
        merged['ai_temperature'] = 0.5

    # كل الذكاء الاصطناعي محلي: نُلزم الإعدادات بذلك ونهاجر أي إعداد قديم.
    old_provider = str(merged.get('ai_provider') or '').strip().lower()
    legacy_remote = old_provider not in ('', 'local')
    if legacy_remote:
        # درجات حرارة الخدمات السحابية القديمة مرتفعة على الموديلات المحلية الصغيرة.
        merged['ai_temperature'] = 0.5
    engine = str(merged.get('ai_engine') or '').strip().lower()
    merged['ai_engine'] = engine if engine in ('auto', 'bundled', 'ollama', 'server') else 'auto'
    model_key = str(merged.get('ai_model_key') or '').strip().lower()
    merged['ai_model_key'] = (model_key if model_key in
                              ('qwen3.5-4b', 'qwen2.5-3b', 'qwen2.5-1.5b', 'qwen2.5-0.5b')
                              else 'qwen3.5-4b')
    model_path = str(merged.get('ai_model_path') or '').strip()
    merged['ai_model_path'] = model_path if model_path.lower().endswith('.gguf') else ''
    base = str(merged.get('ai_base_url') or '').strip().rstrip('/')
    if legacy_remote or not _is_local_url(base):
        base = 'http://127.0.0.1:11434/v1'
    merged['ai_base_url'] = base
    model = str(merged.get('ai_model') or '').strip()
    merged['ai_model'] = 'qwen2.5:3b' if legacy_remote else (model[:120] or 'qwen2.5:3b')
    merged['ai_provider'] = 'local'
    merged['ai_api_key'] = str(merged.get('ai_api_key') or '')
    merged['custom_commands'] = {
        str(k): str(v) for k, v in (merged.get('custom_commands') or {}).items()
    } if isinstance(merged.get('custom_commands'), dict) else {}
    quiet = merged.get('quiet_hours') if isinstance(merged.get('quiet_hours'), dict) else {}
    qs = quiet.get('start', '23:00') if _valid_time(quiet.get('start', '23:00')) else '23:00'
    qe = quiet.get('end', '06:00') if _valid_time(quiet.get('end', '06:00')) else '06:00'
    merged['quiet_hours'] = {'enabled': _as_bool(quiet.get('enabled')), 'start': qs, 'end': qe}
    pos = merged.get('pet_position')
    try:
        merged['pet_position'] = ([float(pos[0]), float(pos[1])]
                                  if isinstance(pos, (list, tuple)) and len(pos) == 2 else None)
    except (TypeError, ValueError):
        merged['pet_position'] = None
    merged['version'] = DEFAULT_SETTINGS['version']
    return merged


def load_settings(base):
    p = os.path.join(base, 'settings.json')
    cur = load_json(p, None)
    merged = normalize_settings(cur)
    if cur != merged:
        save_json(p, merged)
    return merged


def save_settings(base, s):
    return save_json(os.path.join(base, 'settings.json'), s)


def is_distraction(settings, foreground):
    if not foreground:
        return False
    exe = str(foreground.get('exe') or '').lower()
    title = str(foreground.get('title') or '').lower()
    if not exe:
        return False
    allowed = {str(x).lower() for x in settings.get('allowed_exes', [])}
    if settings.get('strict_mode') and exe in allowed:
        return False
    if exe in {str(x).lower() for x in settings.get('distract_exes', [])}:
        return True
    in_browser = exe in {str(x).lower() for x in settings.get('browsers', [])}
    words = [str(x).lower() for x in settings.get('distract_words', [])]
    if in_browser and any(word and word in title for word in words):
        return True
    if settings.get('strict_mode') and not in_browser:
        return True
    return False


def is_fullscreen_game_process(settings, foreground):
    """Identify games that should hide the desktop companion in fullscreen."""
    exe = str((foreground or {}).get('exe') or '').strip().lower()
    if not exe:
        return False
    configured = {str(x).strip().lower()
                  for x in settings.get('fullscreen_game_exes', []) if str(x).strip()}
    if exe in configured:
        return True
    hints = (
        'roblox', 'valorant', 'fortnite', 'league of legends', 'leagueoflegends',
        'genshin', 'yuanshen', 'minecraft', 'counterstrike', 'cs2.exe', 'csgo.exe',
        'dota2', 'r5apex', 'apex', 'overwatch', 'tslgame', 'pubg', 'rainbowsix',
        'rainbow6', 'gta5', 'rocketleague', 'eldenring', 'baldursgate3',
        'win64-shipping'
    )
    return any(hint in exe for hint in hints)


# ---------------------------------------------------------------- الإحصائيات
def today():
    return datetime.date.today().isoformat()


def _date(s):
    try:
        return datetime.date.fromisoformat(s)
    except Exception:
        return None


def minutes_today(base):
    return int(load_json(os.path.join(base, 'stats.json'), {}).get(today(), 0))


def add_minutes(base, m, kind='focus'):
    """يضيف دقائق مذاكرة لليوم ويسجل الجلسة."""
    m = int(m)
    if m <= 0:
        return
    p = os.path.join(base, 'stats.json')
    with _LOCK:
        d = load_json(p, {})
        if not isinstance(d, dict):
            d = {}
        d[today()] = int(d.get(today(), 0)) + m
        save_json(p, d)
        try:
            with open(os.path.join(base, 'sessions.jsonl'), 'a', encoding='utf-8') as f:
                f.write(json.dumps({
                    'date': today(),
                    'time': datetime.datetime.now().strftime('%H:%M'),
                    'minutes': m,
                    'kind': kind,
                }, ensure_ascii=False) + '\n')
        except Exception as e:
            core.log_error('add session: %s' % e)


def minutes_on(base, day):
    return int(load_json(os.path.join(base, 'stats.json'), {}).get(day.isoformat(), 0))


def week_days(today_date=None):
    """أيام الأسبوع الحالي من الاثنين إلى الأحد."""
    d = today_date or datetime.date.today()
    start = d - datetime.timedelta(days=d.weekday())
    return [start + datetime.timedelta(days=i) for i in range(7)]


def week_stats(base):
    days = week_days()
    return [(d, minutes_on(base, d)) for d in days]


def week_minutes(base):
    return sum(m for _, m in week_stats(base))


def last_days(base, n=7):
    d = datetime.date.today()
    out = []
    for i in range(n - 1, -1, -1):
        day = d - datetime.timedelta(days=i)
        out.append((day, minutes_on(base, day)))
    return out


def streak_days(base):
    stats = load_json(os.path.join(base, 'stats.json'), {})
    if not isinstance(stats, dict):
        return 0
    d = datetime.date.today()
    if int(stats.get(d.isoformat(), 0)) <= 0:
        d -= datetime.timedelta(days=1)
    n = 0
    while int(stats.get(d.isoformat(), 0)) > 0:
        n += 1
        d -= datetime.timedelta(days=1)
    return n


def in_quiet_hours(s, now=None):
    q = s.get('quiet_hours') or {}
    if not q.get('enabled'):
        return False
    now = now or datetime.datetime.now()
    try:
        sh, sm = [int(x) for x in str(q.get('start', '23:00')).split(':')]
        eh, em = [int(x) for x in str(q.get('end', '06:00')).split(':')]
    except Exception:
        return False
    cur = now.hour * 60 + now.minute
    a, b = sh * 60 + sm, eh * 60 + em
    if a == b:
        return False
    if a < b:
        return a <= cur < b
    return cur >= a or cur < b


# ---------------------------------------------------------------- جداول الأسماء
_APP = {
    'كروم': 'chrome', 'قوقل كروم': 'chrome', 'جوجل كروم': 'chrome',
    'chrome': 'chrome', 'ايدج': 'edge', 'edge': 'edge', 'اوبرا': 'opera',
    'فايرفوكس': 'firefox', 'firefox': 'firefox',
    'ديسكورد': 'discord', 'discord': 'discord',
    'واتساب': 'whatsapp', 'واتس اب': 'whatsapp', 'whatsapp': 'whatsapp',
    'تليجرام': 'telegram', 'تيليجرام': 'telegram', 'telegram': 'telegram',
    'سبوتيفاي': 'spotify', 'spotify': 'spotify',
    'ستيم': 'steam', 'steam': 'steam',
    'ماين كرافت': 'minecraft', 'ماينكرافت': 'minecraft', 'minecraft': 'minecraft',
    'فوكس': 'focus to-do', 'فوكس تو دو': 'focus to-do',
    'focus': 'focus to-do',
    'focus to do': 'focus to-do', 'focus todo': 'focus to-do',
    'focus to-do': 'focus to-do', 'focustodo': 'focus to-do',
    'فيجوال ستوديو كود': 'visual studio code', 'vscode': 'visual studio code',
    'vs code': 'visual studio code', 'code': 'visual studio code',
    'انتليج': 'intellij', 'ايديا': 'intellij', 'intellij': 'intellij',
    'ورد': 'word', 'word': 'word', 'اكسل': 'excel', 'excel': 'excel',
    'بوربوينت': 'powerpoint', 'powerpoint': 'powerpoint',
    'زوم': 'zoom', 'zoom': 'zoom', 'تيمز': 'teams', 'teams': 'teams',
    'اوبس': 'obs', 'obs': 'obs', 'فوتوشوب': 'photoshop', 'كانفا': 'canva',
}
APP_ALIASES = {key(k): v for k, v in _APP.items()}

_BUILTIN = {
    'الحاسبه': 'calc.exe', 'حاسبه': 'calc.exe', 'calculator': 'calc.exe', 'calc': 'calc.exe',
    'المفكره': 'notepad.exe', 'نوتباد': 'notepad.exe', 'notepad': 'notepad.exe',
    'الرسام': 'mspaint.exe', 'paint': 'mspaint.exe',
    'cmd': 'console:cmd.exe', 'موجه الاوامر': 'console:cmd.exe',
    'powershell': 'console:powershell.exe', 'باورشيل': 'console:powershell.exe',
    'مدير المهام': 'taskmgr.exe', 'task manager': 'taskmgr.exe',
    'الاعدادات': 'uri:ms-settings:', 'اعدادات': 'uri:ms-settings:', 'settings': 'uri:ms-settings:',
    'اعدادات ويندوز': 'uri:ms-settings:', 'windows settings': 'uri:ms-settings:',
    'لوحه التحكم': 'control.exe', 'control panel': 'control.exe',
    'متصفح الملفات': 'explorer.exe', 'الملفات': 'explorer.exe', 'explorer': 'explorer.exe',
    'اداه القطع': 'snippingtool.exe', 'snipping tool': 'snippingtool.exe',
    'الكاميرا': 'uri:microsoft.windows.camera:', 'camera': 'uri:microsoft.windows.camera:',
}
BUILTIN = {key(k): v for k, v in _BUILTIN.items()}

_SITES = {
    'يوتيوب': 'https://www.youtube.com', 'youtube': 'https://www.youtube.com',
    'جوجل': 'https://www.google.com', 'قوقل': 'https://www.google.com',
    'google': 'https://www.google.com',
    'جيت هب': 'https://github.com', 'github': 'https://github.com',
    'كلود': 'https://claude.ai', 'claude': 'https://claude.ai',
    'شات جي بي تي': 'https://chatgpt.com', 'chatgpt': 'https://chatgpt.com',
    'واتساب ويب': 'https://web.whatsapp.com',
    'تويتر': 'https://x.com', 'x': 'https://x.com',
    'موقعي': 'https://alf5mdev.site.je',
}
SITES = {key(k): v for k, v in _SITES.items()}

_FOLDERS = {
    'التنزيلات': 'Downloads', 'تنزيلات': 'Downloads', 'downloads': 'Downloads',
    'المستندات': 'Documents', 'مستندات': 'Documents', 'documents': 'Documents',
    'سطح المكتب': 'Desktop', 'desktop': 'Desktop',
    'الصور': 'Pictures', 'صور': 'Pictures', 'pictures': 'Pictures',
    'الفيديوهات': 'Videos', 'فيديوهات': 'Videos', 'videos': 'Videos',
    'الموسيقى': 'Music', 'موسيقى': 'Music', 'music': 'Music',
}
FOLDERS = {key(k): v for k, v in _FOLDERS.items()}

_PROC = {
    'chrome': 'chrome.exe', 'edge': 'msedge.exe', 'firefox': 'firefox.exe',
    'opera': 'opera.exe', 'discord': 'discord.exe', 'spotify': 'spotify.exe',
    'steam': 'steam.exe', 'whatsapp': 'whatsapp.exe', 'telegram': 'telegram.exe',
    'visual studio code': 'code.exe', 'notepad': 'notepad.exe', 'zoom': 'zoom.exe',
    'word': 'winword.exe', 'excel': 'excel.exe', 'powerpoint': 'powerpnt.exe',
    'minecraft': 'minecraft.exe', 'obs': 'obs64.exe',
    'الحاسبه': 'calculatorapp.exe', 'calc': 'calculatorapp.exe',
}
PROC = {key(k): v for k, v in _PROC.items()}


def folder_path(k):
    f = FOLDERS.get(k)
    return os.path.join(os.path.expanduser('~'), f) if f else None


def url_from(name):
    n = (name or '').strip().replace(' ', '')
    if re.match(r'^https?://', n, re.I):
        return n
    if re.match(r'^[\w-]+(\.[\w-]+)*\.[a-z]{2,}(/\S*)?$', n, re.I):
        return 'https://' + n
    return None


def process_name(name):
    k = key(name)
    term = APP_ALIASES.get(k, name)
    pk = key(term)
    if pk in PROC:
        return PROC[pk]
    base = re.sub(r'[^a-z0-9.]+', '', term.lower())
    if not base:
        return None
    return base if base.endswith('.exe') else base + '.exe'


# ---------------------------------------------------------------- مطابقة التطبيقات
def _rank(names, k):
    best = None
    for nk, payload in names:
        if not nk or 'uninstall' in nk or 'ازاله' in nk:
            continue
        if nk == k:
            r = 0
        elif nk.startswith(k):
            r = 1
        elif len(k) >= 3 and k in nk:
            r = 2
        else:
            continue
        cand = (r, len(nk), payload)
        if best is None or cand[:2] < best[:2]:
            best = cand
    return best[2] if best else None


def match_start_menu(term, items):
    """items: [(key(name), path)]"""
    return _rank(items, key(term))


def match_store(term, apps):
    """apps: [{'Name':..,'AppID':..}]"""
    return _rank([(key(a.get('Name', '')), a) for a in apps], key(term))


# ---------------------------------------------------------------- فهم الأوامر
FILLER_RE = re.compile(
    r'(?:^|\s)(?:' + '|'.join(re.escape(w) for w in W(
        'لو سمحت', 'من فضلك', 'الفخم الصغير', 'الفخم', 'يا', 'please', 'pls',
        'plz', 'ممكن', 'بليز', 'تكفى', 'تكفي')) + r')(?=\s|$)')

STOP_W = W('وقف', 'اوقف', 'الغ', 'الغي', 'stop', 'cancel', 'كنسل', 'ايقاف', 'سكر', 'اطفي')
TIMER_W = W('مؤقت', 'بومودورو', 'pomodoro', 'timer', 'تايمر')
STUDY_RE = re.compile(r'(?:^|\s)(?:ذاكر|ابدا مذاكره|مذاكره|study)(?:\s|$)')
DEVICE = W('الجهاز', 'الكمبيوتر', 'الحاسوب', 'اللابتوب', 'لابتوب', 'الشاشه', 'الحاسب',
           'pc', 'computer', 'laptop')
SEARCH_RE = re.compile(r'^(?:ابحث|دور|سيرش|search|google|قوقل|جوجل)'
                       r'\s*(?:(?:عن|لي|في|on|about)\s+)*(.+)$')
CLOSE_RE = re.compile(r'^(?:اغلق|اقفل|سكر|سكري|انهي|close|kill|quit)\s+'
                      r'(?:تطبيق|برنامج|app)?\s*(.+)$')
ALLOW_APP_RE = re.compile(
    r'^(?:سيب|اترك|خلي|خل|اسمح|لا تغلق|لا تقفل|لا تسكر|لا تصغر|allow|leave|keep)\s+'
    r'(?:لي\s+)?(?:التطبيق|البرنامج|تطبيق|برنامج|app|program)?\s*'
    r'(.+?)(?:\s+(?:مفتوح|شغال|يشتغل|يتكر\w*|open|running|بدون اغلاق))?$')
BLOCK_APP_RE = re.compile(
    r'^(?:احظر|امنع|الغ السماح|الغي السماح|الغ استثناء|الغي استثناء|block|unallow)\s+'
    r'(?:التطبيق|البرنامج|تطبيق|برنامج|app|program)?\s*(.+)$')
OPEN_RE = re.compile(r'^(?:افتح|افتحلي|شغل|شغلي|شغللي|ادخل|روح|وديني|open|launch|run|start)\s+'
                     r'(?:لي\s+)?(?:تطبيق|برنامج|موقع|مجلد|app|program|site|website|folder)?\s*(.+)$')
GOAL_RE = re.compile(r'^(?:هدف|هدفي|حدد هدف|اجعل الهدف|daily goal)\s*(\d+)\s*(?:دقيقه|دقايق|دقائق|min|minutes?)?$')
REMIND_RE = re.compile(r'^(?:ذكرني|نبهني|تذكير|remind me)\s*(?:بعد|after|in)?\s*'
                       r'(\d+)\s*(?:دقيقه|دقايق|دقائق|min|mins|minute|minutes?)?\s*'
                       r'(?:ان|عن|ب|with|to)?\s*(.*)$')


def _num(t):
    m = re.search(r'(\d+)', t)
    return int(m.group(1)) if m else None


def _phrase(t, phrases):
    """يطابق عبارة كاملة بعد التنظيف."""
    return norm(t).strip(' ?؟!.،,') in W(*phrases)


def parse_command(text, custom=None):
    t = norm(text).strip()
    t = FILLER_RE.sub(' ', t)
    t = re.sub(r'\s+', ' ', t).strip(' ?؟!.،,')
    if not t:
        return {'kind': 'empty'}

    for phrase, target in (custom or {}).items():
        pk = key(phrase)
        if len(pk) >= 3 and pk in key(t):
            return {'kind': 'custom', 'target': target, 'name': phrase}

    toks = t.split()

    if _phrase(t, ('مساعده', 'help', 'اوامر', 'الاوامر', 'ايش تقدر', 'وش تقدر',
                   'شنو تقدر', 'ايش تسوي', 'وش تسوي')):
        return {'kind': 'help'}
    if len(toks) <= 4 and has(t, W('هلا', 'مرحبا', 'السلام', 'اهلا', 'هاي',
                                   'hi', 'hello', 'صباح', 'مساء', 'هلا والله')):
        return {'kind': 'greet'}
    if _phrase(t, ('شكرا', 'مشكور', 'يعطيك العافيه', 'يعطيك العافية', 'تسلم',
                   'thanks', 'thank you', 'thx')):
        return {'kind': 'thanks'}
    if _phrase(t, ('من انت', 'منو انت', 'من أنت', 'اسمك', 'وش اسمك', 'منو انت؟',
                   'who are you', 'your name')):
        return {'kind': 'identity'}

    # إعدادات التطبيق نفسها (قبل "افتح الإعدادات" حتى لا تفتح إعدادات ويندوز)
    if has(t, W('اعدادات الفخم', 'اعدادات التطبيق', 'اعدادات البرنامج',
                'setting', 'settings app', 'app settings')) or \
            (has(t, W('اعدادات', 'settings')) and
             not has(t, W('ويندوز', 'windows'))):
        return {'kind': 'settings'}

    if has(t, W('صارم', 'صارمه', 'strict')) and has(t, W('وضع', 'فعل', 'شغل', 'اطفي', 'وقف', 'off')):
        off = has(t, W('اطفي', 'طفي', 'وقف', 'اوقف', 'off', 'الغ', 'الغي', 'سكر'))
        return {'kind': 'strict_mode', 'on': not off}

    if has(t, W('وش فاتح', 'شو فاتح', 'ايش فاتح', 'ايش مفتوح',
                'ما النافذه', 'what is open', 'active window', 'current window')):
        return {'kind': 'active_window'}

    if has(t, W('حلل جلستي', 'تحليل الجلسه', 'session analysis')):
        return {'kind': 'session_analysis'}

    if has(t, W('خطط لي', 'خطه مذاكره', 'study plan')):
        return {'kind': 'study_plan'}

    if has(t, W('اطفاء', 'ايقاف التشغيل', 'شات داون', 'shutdown', 'الاطفاء')) and has(t, STOP_W):
        return {'kind': 'cancel_shutdown'}

    if 'وضع' in t and has(t, W('مذاكره', 'تركيز')):
        off = has(t, W('اطفي', 'طفي', 'وقف', 'اوقف', 'off', 'الغ', 'الغي', 'سكر'))
        return {'kind': 'study_mode', 'on': not off}

    if _phrase(t, ('اخرج', 'اخرج من البرنامج', 'اقفل البرنامج', 'سكر البرنامج',
                   'انهي البرنامج', 'اطلع', 'quit', 'exit')):
        return {'kind': 'quit'}
    if _phrase(t, ('اختف', 'اخفيك', 'روح بعيد', 'باي', 'مع السلامه', 'hide')):
        return {'kind': 'hide'}

    if has(t, W('كم ذاكرت', 'كم ذاكرنا', 'احصائيات', 'احصائيه', 'stats', 'تقدمي',
                'كم مذاكره')) or _phrase(t, ('احصائيات', 'تقدمي')):
        if has(t, W('اسبوع', 'week', 'الاسبوع')):
            return {'kind': 'stats_week'}
        return {'kind': 'stats'}

    if has(t, W('كم باقي', 'باقي كم', 'الوقت المتبقي', 'remaining')):
        return {'kind': 'timer_remaining'}

    m = ALLOW_APP_RE.match(t)
    if m and m.group(1).strip():
        return {'kind': 'allow_app', 'name': m.group(1).strip()}
    m = BLOCK_APP_RE.match(t)
    if m and m.group(1).strip():
        return {'kind': 'block_app', 'name': m.group(1).strip()}

    m = GOAL_RE.match(t)
    if m:
        return {'kind': 'goal_set', 'minutes': max(5, min(720, int(m.group(1))))}

    m = REMIND_RE.match(t)
    if m and has(t, W('ذكرني', 'نبهني', 'تذكير', 'remind')):
        mins = max(1, min(600, int(m.group(1))))
        note = (m.group(2) or '').strip()
        return {'kind': 'remind', 'minutes': mins, 'text': note}

    # --- مؤقت المذاكرة
    if has(t, TIMER_W) or STUDY_RE.search(t):
        if has(t, STOP_W):
            return {'kind': 'timer_stop'}
        n = _num(t)
        if n is None:
            if 'نص ساعه' in t or 'نصف ساعه' in t:
                n = 30
            elif 'ساعتين' in t:
                n = 120
            elif 'ساعه' in t:
                n = 60
        if n is not None:
            n = max(1, min(180, n))
        return {'kind': 'timer_start', 'minutes': n,
                'focus_app': has(t, W('focus', 'فوكس'))}

    if _phrase(t, ('وقف', 'اوقف', 'توقف', 'ستوب', 'stop')) and not has(t, W('الموسيقى', 'الاغنيه', 'الصوت')):
        return {'kind': 'timer_stop'}

    if has(t, W('استراحه', 'بريك', 'break')) and not has(t, W('وقت الاستراحه')):
        n = _num(t)
        return {'kind': 'break_start', 'minutes': n}

    # --- الصوت والميديا
    if has(t, W('كتم', 'ميوت', 'mute')):
        return {'kind': 'volume', 'dir': 'mute'}
    if has(t, W('صوت', 'volume')):
        n = _num(t)
        if has(t, W('ارفع', 'زود', 'زيد', 'اعلي', 'عالي', 'كبر', 'up')):
            return {'kind': 'volume', 'dir': 'up', 'n': n}
        if has(t, W('اخفض', 'نزل', 'وطي', 'اقل', 'خفض', 'قلل', 'صغر', 'down')):
            return {'kind': 'volume', 'dir': 'down', 'n': n}
    if has(t, W('الاغنيه التاليه', 'التاليه', 'التالي', 'next')):
        return {'kind': 'media', 'what': 'next'}
    if has(t, W('الاغنيه السابقه', 'السابقه', 'السابق', 'previous', 'prev')):
        return {'kind': 'media', 'what': 'prev'}
    if has(t, W('الموسيقي', 'الاغنيه', 'الاغاني', 'pause', 'play', 'بوز')) and \
            has(t, W('وقف', 'اوقف', 'شغل', 'كمل', 'pause', 'play', 'بوز', 'ايقاف')):
        return {'kind': 'media', 'what': 'playpause'}

    # --- لقطة شاشة
    if has(t, W('لقطه', 'سكرين شوت', 'سكرينشوت', 'screenshot', 'صور الشاشه', 'تصوير الشاشه')):
        return {'kind': 'screenshot'}

    if has(t, W('نام', 'ارقد', 'نوم', 'sleep')) and not has(t, DEVICE):
        minutes = _num(t)
        if minutes and has(t, W('ساعه', 'ساعات', 'hour', 'hours', 'hr')):
            minutes *= 60
        return {'kind': 'pet_sleep',
                'minutes': None if minutes is None else max(1, min(240, minutes))}

    # --- الجهاز
    dev = has(t, DEVICE)
    if dev and has(t, W('قفل', 'اقفل', 'lock')):
        return {'kind': 'lock'}
    if has(t, W('اعاده التشغيل', 'اعاده تشغيل', 'اعد تشغيل', 'ريستارت', 'restart', 'reboot')):
        return {'kind': 'restart'}
    if has(t, W('اطفي', 'طفي', 'اطفاء', 'شات داون', 'shutdown', 'اغلق الجهاز', 'سكر الجهاز')):
        return {'kind': 'shutdown'}
    if has(t, W('نيم', 'نوم', 'سبات', 'sleep')) and (dev or 'sleep' in t):
        return {'kind': 'sleep'}
    if has(t, W('سطح المكتب')) and has(t, W('اظهر', 'صغر', 'وريني', 'ورني', 'show', 'minimize')):
        return {'kind': 'show_desktop'}

    m = SEARCH_RE.match(t)
    if m:
        return {'kind': 'search', 'q': m.group(1).strip()}

    if has(t, W('كم الساعه', 'الساعه كم', 'كم الوقت', 'الوقت كم', 'what time')) or \
            _phrase(t, ('الساعه', 'الوقت', 'time')):
        return {'kind': 'time'}
    if has(t, W('كم التاريخ', 'تاريخ اليوم', 'اليوم كم', 'what date')) or _phrase(t, ('التاريخ', 'date')):
        return {'kind': 'date'}

    m = CLOSE_RE.match(t)
    if m:
        return {'kind': 'close', 'name': m.group(1).strip()}
    m = OPEN_RE.match(t)
    if m:
        return {'kind': 'open', 'name': m.group(1).strip()}

    k = key(t)
    if k in APP_ALIASES or k in BUILTIN or k in SITES or k in FOLDERS or url_from(t):
        return {'kind': 'open', 'name': t}

    return {'kind': 'unknown'}


HELP_LINES = [
    'افتح كروم / افتح ديسكورد / افتح Focus To-Do  (أي تطبيق مثبّت عندك)',
    'افتح التنزيلات / افتح يوتيوب / افتح alf5mdev.site.je',
    'مؤقت 25   |   مؤقت 45 في Focus To-Do   |   وقف المؤقت',
    'استراحة 5   |   هدف 120   |   كم ذاكرت؟   |   إحصائيات الأسبوع',
    'ارفع الصوت / نزّل الصوت / كتم   |   وقف الموسيقى / الأغنية التالية',
    'لقطة شاشة   |   اظهر سطح المكتب   |   ابحث عن ...',
    'اغلق كروم   |   اقفل الجهاز   |   اطفي الجهاز   |   الغ الإطفاء',
    'ذكرني بعد 10 دقائق أشرب ماء   |   وضع المذاكرة شغّل / اطفي',
    'فعّل الوضع الصارم / اطفي الوضع الصارم   |   وش فاتح الحين؟',
    'خطط لي   |   حلّل جلستي   |   كم باقي؟',
    'نام 5   |   إيقاظ   |   اخف 10 دقائق',
    'الإعدادات   |   مساعدة   |   اخرج',
    'أوامرك الخاصة: أضفها في settings.json داخل custom_commands',
]
