# -*- coding: utf-8 -*-
"""محرك الذكاء الاصطناعي المحلي — يعمل بدون إنترنت وبدون أي مفتاح API.

الترتيب حسب إعداد «المحرك»:
  1) bundled : llama.cpp مدمج (llama-server.exe) + موديل GGUF محلي.
  2) ollama  : Ollama على الجهاز (127.0.0.1:11434) — محلي أيضًا.
  3) server  : أي خادم محلي متوافق مع OpenAI (LM Studio مثلًا).
  4) auto    : يجرّب ما سبق بالترتيب، وإن لم يوجد شيء يرجع لمدرّب coach المحلي.

لا يرسل أي بيانات خارج الجهاز: كل الروابط يجب أن تكون localhost.
"""
import atexit
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import core

# ---------------------------------------------------------------- المسارات
LOCAL_DIR = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),
                         core.APP_ID)
MODELS_DIR = os.path.join(LOCAL_DIR, 'models')
RUNTIME_DIR = os.path.join(LOCAL_DIR, 'runtime')
LOG_PATH = os.path.join(RUNTIME_DIR, 'llama-server.log')

# ---------------------------------------------------------------- الموديلات
# موديلات Qwen2.5-Instruct: جيدة في العربية وتعمل على أجهزة متوسطة.
MODEL_PRESETS = {
    'qwen3.5-4b': {
        'label': 'Qwen3.5 4B — موصى به (أفضل عربية)',
        'file': 'qwen3.5-4b-instruct-q4_k_m.gguf',
        'url': ('https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/'
                'resolve/main/Qwen3.5-4B-Q4_K_M.gguf'),
        'size': 2614 * 1024 * 1024,
        'ctx': 3072,
    },
    'qwen2.5-3b': {
        'label': 'Qwen2.5 3B — متوازن',
        'file': 'qwen2.5-3b-instruct-q4_k_m.gguf',
        'url': ('https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/'
                'resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf'),
        'size': 2007 * 1024 * 1024,
        'ctx': 4096,
    },
    'qwen2.5-1.5b': {
        'label': 'Qwen2.5 1.5B — أسرع وأخف',
        'file': 'qwen2.5-1.5b-instruct-q4_k_m.gguf',
        'url': ('https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/'
                'resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf'),
        'size': 1065 * 1024 * 1024,
        'ctx': 4096,
    },
    'qwen2.5-0.5b': {
        'label': 'Qwen2.5 0.5B — الأصغر (لأجهزة ضعيفة)',
        'file': 'qwen2.5-0.5b-instruct-q4_k_m.gguf',
        'url': ('https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/'
                'resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf'),
        'size': 468 * 1024 * 1024,
        'ctx': 4096,
    },
}
DEFAULT_MODEL_KEY = 'qwen3.5-4b'

# إصدار llama.cpp المستخدم للتنزيل التلقائي (نسخة ويندوز).
LLAMA_TAG = 'b12864'
LLAMA_URLS = {
    'vulkan': ('https://github.com/ggml-org/llama.cpp/releases/download/%s/'
               'llama-%s-bin-win-vulkan-x64.zip' % (LLAMA_TAG, LLAMA_TAG)),
    'cpu': ('https://github.com/ggml-org/llama.cpp/releases/download/%s/'
            'llama-%s-bin-win-cpu-x64.zip' % (LLAMA_TAG, LLAMA_TAG)),
}
GITHUB_RELEASES_API = ('https://api.github.com/repos/ggml-org/llama.cpp/'
                       'releases?per_page=10')

ENGINES = ('auto', 'bundled', 'ollama', 'server')
ENGINE_LABELS = {
    'auto': 'تلقائي — يختار أفضل محرك متاح',
    'bundled': 'مدمج — llama.cpp يعمل داخل البرنامج',
    'ollama': 'Ollama — إن كان مثبتًا على الجهاز',
    'server': 'خادم محلي — LM Studio أو ما يشابهه',
}
DEFAULT_OLLAMA_BASE = 'http://127.0.0.1:11434/v1'
DEFAULT_SERVER_BASE = 'http://127.0.0.1:1234/v1'
DEFAULT_OLLAMA_MODEL = 'qwen2.5:3b'

MAX_OUTPUT_TOKENS = 1024
START_TIMEOUT = 150          # ثواني انتظار تحميل الموديل أول مرة
CHAT_TIMEOUT = 120
_LOCAL_HOSTS = ('127.0.0.1', 'localhost', '::1', '0.0.0.0')


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------- حالة عامة
_LOCK = threading.RLock()
_PROC = None
_PORT = None
_VARIANT = None
_STATUS_CACHE = {'key': None, 'at': 0.0, 'value': None}

if os.name == 'nt':
    _NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)
else:
    _NO_WINDOW = 0


# ---------------------------------------------------------------- أدوات
def _ensure_dir(path):
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass
    return path


def _mb(size):
    try:
        return '%.0f MB' % (float(size) / (1024 * 1024))
    except (TypeError, ValueError):
        return '؟'


def preset(key):
    return MODEL_PRESETS.get(str(key or ''), MODEL_PRESETS[DEFAULT_MODEL_KEY])


def preset_path(key):
    return os.path.join(MODELS_DIR, preset(key)['file'])


def is_local_url(url):
    """صحيح فقط إذا كان الرابط على نفس الجهاز (لا سحابة)."""
    try:
        parsed = urllib.parse.urlparse(str(url or '').strip())
    except ValueError:
        return False
    if parsed.scheme not in ('http', 'https'):
        return False
    host = (parsed.hostname or '').lower()
    return host in _LOCAL_HOSTS or host.endswith('.localhost')


def normalize_engine(value):
    v = str(value or '').strip().lower()
    return v if v in ENGINES else 'auto'


def model_file_ok(path):
    """ملف GGUF حقيقي وكبير بما يكفي (يمنع ملفات نصف محمّلة)."""
    try:
        return (bool(path) and os.path.isfile(path)
                and path.lower().endswith('.gguf')
                and os.path.getsize(path) > 64 * 1024 * 1024)
    except OSError:
        return False


def resolve_model(settings):
    """يرجع مسار الموديل المحلي المستخدم، أو None."""
    custom = str((settings or {}).get('ai_model_path') or '').strip()
    if custom and model_file_ok(custom):
        return custom
    if custom and os.path.isfile(custom):
        return custom          # ملف موجود لكن قد يكون صغيرًا: نترك llama.cpp يحكم
    path = preset_path((settings or {}).get('ai_model_key'))
    return path if os.path.isfile(path) else None


def find_server_exe(variant=None):
    """يبحث عن llama-server.exe داخل مجلد التشغيل."""
    variants = [variant] if variant else ['vulkan', 'cpu']
    for name in variants:
        root = os.path.join(RUNTIME_DIR, name)
        if not os.path.isdir(root):
            continue
        for base, _dirs, files in os.walk(root):
            for f in files:
                if f.lower() == 'llama-server.exe':
                    return os.path.join(base, f)
    return None


def _http_json(url, payload=None, timeout=5, headers=None):
    h = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    if headers:
        h.update(headers)
    data = json.dumps(payload).encode('utf-8') if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=h,
                                 method='POST' if data else 'GET')
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8', 'replace') or '{}')


def _model_ids(base, timeout=1.5):
    """أسماء الموديلات المتاحة على خادم محلي (فارغة = غير صالح)."""
    try:
        if not is_local_url(base):
            return []
        obj = _http_json(base.rstrip('/') + '/models', timeout=timeout)
        ids = [str(m.get('id')) for m in (obj.get('data') or [])
               if isinstance(m, dict) and m.get('id')]
        return ids
    except Exception:
        return []


def _models_ok(base, timeout=1.5):
    return bool(_model_ids(base, timeout))


def _free_port(start=8099, tries=12):
    for port in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    return start


# ---------------------------------------------------------------- التنزيل
def download_file(url, dest, progress=None, cancel=None, timeout=60):
    """ينزّل ملفًا إلى dest مع دعم الإلغاء والتقدّم. يرجع dest."""
    _ensure_dir(os.path.dirname(dest))
    tmp = dest + '.part'
    try:
        if os.path.exists(tmp):
            os.remove(tmp)
    except OSError:
        pass
    req = urllib.request.Request(url, headers={'User-Agent': 'AlfakhmAlSagheer-local'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, \
                open(tmp, 'wb') as out:
            total = int(resp.headers.get('Content-Length') or 0)
            done = 0
            while True:
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress is not None:
                    try:
                        progress(done, total)
                    except Exception:
                        pass
        if total and os.path.getsize(tmp) != total:
            raise IOError('الملف نزل ناقصًا')
        os.replace(tmp, dest)
        return dest
    except Cancelled:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _safe_extract(zip_path, target):
    _ensure_dir(target)
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            name = info.filename.replace('\\', '/')
            if name.startswith('/') or '..' in name.split('/'):
                continue
            out = os.path.join(target, name)
            if info.is_dir():
                _ensure_dir(out)
                continue
            _ensure_dir(os.path.dirname(out))
            with zf.open(info) as src, open(out, 'wb') as dst:
                shutil.copyfileobj(src, dst)


def _runtime_asset_url(kind):
    """يحاول جلب أحدث بناء ويندوز من GitHub، وإلا يستخدم الرابط المثبّت."""
    try:
        rels = _http_json(GITHUB_RELEASES_API, timeout=10)
        want = 'bin-win-%s-x64.zip' % kind
        if isinstance(rels, list):
            for rel in rels:
                for asset in rel.get('assets') or []:
                    name = str(asset.get('name') or '')
                    if name.endswith(want) and asset.get('browser_download_url'):
                        return asset['browser_download_url']
    except Exception as e:
        core.log_info('local_ai: تعذر قراءة إصدارات llama.cpp (%r)' % e)
    return LLAMA_URLS[kind]


def install_runtime(progress=None, cancel=None):
    """ينزّل llama-server (Vulkan ثم CPU كاحتياط). يرجع مسار الـexe."""
    _ensure_dir(RUNTIME_DIR)
    exe = find_server_exe()
    if exe:
        return exe
    last_err = None
    for kind in ('vulkan', 'cpu'):
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        url = _runtime_asset_url(kind)
        zpath = os.path.join(RUNTIME_DIR, 'llama-%s.zip' % kind)
        try:
            download_file(url, zpath,
                          progress=(lambda d, t, _k=kind: progress and progress(_k, d, t))
                          if progress else None,
                          cancel=cancel)
            _safe_extract(zpath, os.path.join(RUNTIME_DIR, kind))
            exe = find_server_exe(kind)
            if exe:
                try:
                    os.remove(zpath)
                except OSError:
                    pass
                core.log_info('local_ai: تم تجهيز llama-server (%s) في %s' % (kind, exe))
                return exe
        except Cancelled:
            raise
        except Exception as e:
            last_err = e
            core.log_info('local_ai: فشل تجهيز محرك %s (%r)' % (kind, e))
    raise RuntimeError('تعذر تجهيز المحرك المحلي: %s' % (last_err or 'خطأ غير معروف'))


def install_model(key, progress=None, cancel=None):
    """ينزّل موديل GGUF المطلوب إن لم يكن موجودًا. يرجع مساره."""
    meta = preset(key)
    path = os.path.join(_ensure_dir(MODELS_DIR), meta['file'])
    if os.path.isfile(path) and os.path.getsize(path) > 64 * 1024 * 1024:
        return path
    download_file(meta['url'], path,
                  progress=(lambda d, t: progress and progress(d, t)) if progress else None,
                  cancel=cancel)
    return path


def install(settings, progress=None, cancel=None):
    """تهيئة كاملة: محرك + موديل. progress(مرحلة, تم, إجمالي) بالبايت."""
    def phase(name):
        if progress:
            try:
                progress(name, 0, 0)
            except Exception:
                pass

    phase('المحرك')
    exe = install_runtime(progress=(lambda k, d, t: progress and progress('المحرك', d, t))
                          if progress else None, cancel=cancel)
    phase('الموديل')
    path = install_model((settings or {}).get('ai_model_key'),
                         progress=(lambda d, t: progress and progress('الموديل', d, t))
                         if progress else None, cancel=cancel)
    return exe, path


# ---------------------------------------------------------------- الخادم المدمج
def _tail_log(lines=12):
    try:
        with open(LOG_PATH, 'rb') as f:
            data = f.read()[-4000:].decode('utf-8', 'replace')
        return '\n'.join([ln for ln in data.splitlines() if ln.strip()][-lines:])
    except OSError:
        return ''


def _server_alive():
    global _PROC
    try:
        return (_PROC is not None and _PROC.poll() is None
                and _models_ok('http://127.0.0.1:%d/v1' % _PORT, 1.0))
    except Exception:
        return False


def _start_bundled(settings):
    """يشغّل llama-server عند الحاجة. يرجع (base, None) أو (None, خطأ)."""
    global _PROC, _PORT, _VARIANT
    with _LOCK:
        if _server_alive():
            return 'http://127.0.0.1:%d/v1' % _PORT, None
        model = resolve_model(settings)
        if not model:
            return None, 'ما فيه موديل محلي جاهز. من الإعدادات ← الذكاء الاصطناعي اضغط «تهيئة المحرك المحلي».'
        exe = find_server_exe()
        if not exe:
            return None, 'محرك llama.cpp غير مثبّت. اضغط «تهيئة المحرك المحلي» في الإعدادات.'
        meta = preset(settings.get('ai_model_key'))
        ctx = int(meta.get('ctx') or 4096)
        threads = max(2, (os.cpu_count() or 4) // 2)
        _ensure_dir(RUNTIME_DIR)
        errors = []
        for variant in ('vulkan', 'cpu'):
            exe = find_server_exe(variant)
            if not exe:
                continue
            port = _free_port()
            args = [exe, '-m', model, '--host', '127.0.0.1', '--port', str(port),
                    '-c', str(ctx), '-t', str(threads), '--alias', 'local',
                    '-ngl', ('99' if variant == 'vulkan' else '0')]
            try:
                log = open(LOG_PATH, 'ab')
                log.write(('\n=== %s | %s ===\n' % (
                    time.strftime('%Y-%m-%d %H:%M:%S'), ' '.join(args))).encode('utf-8'))
                log.flush()
                proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT,
                                        stdin=subprocess.DEVNULL,
                                        creationflags=_NO_WINDOW,
                                        cwd=os.path.dirname(exe))
            except Exception as e:
                errors.append('%s: %r' % (variant, e))
                continue
            _PROC, _PORT, _VARIANT = proc, port, variant
            deadline = time.time() + START_TIMEOUT
            while time.time() < deadline:
                if proc.poll() is not None:
                    break
                if _models_ok('http://127.0.0.1:%d/v1' % port, 1.0):
                    core.log_info('local_ai: المحرك جاهز على المنفذ %d (%s)' % (port, variant))
                    return 'http://127.0.0.1:%d/v1' % port, None
                time.sleep(1.0)
            try:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            _PROC = None
            errors.append('%s: %s' % (variant, (_tail_log(6) or 'توقف بدون رسالة')[-400:]))
        return None, ('تعذر تشغيل المحرك المحلي. ' + ' | '.join(errors))[-700:]


# ---------------------------------------------------------------- الحالة
def _engine_base_model(settings):
    """يرجع (اسم_المحرك, base, model) للخادم الخارجي المحلي."""
    base = str(settings.get('ai_base_url') or '').strip().rstrip('/')
    if not is_local_url(base):
        base = DEFAULT_OLLAMA_BASE
    if not base.endswith('/v1'):
        base += '/v1'
    model = str(settings.get('ai_model') or '').strip()
    if not model:
        model = DEFAULT_OLLAMA_MODEL
    return base, model


def _status_key(settings):
    return (normalize_engine(settings.get('ai_engine')),
            str(settings.get('ai_model_key') or ''),
            str(settings.get('ai_model_path') or ''),
            str(settings.get('ai_base_url') or ''),
            str(settings.get('ai_model') or ''))


def status(settings, refresh=False):
    """حالة المحرك المحلي: dict(ready, engine, detail, base, model)."""
    key = _status_key(settings)
    now = time.monotonic()
    if (not refresh and _STATUS_CACHE['key'] == key
            and now - _STATUS_CACHE['at'] < 15):
        return _STATUS_CACHE['value']
    engine = normalize_engine(settings.get('ai_engine'))
    model = resolve_model(settings)
    exe = find_server_exe()
    base, model_name = _engine_base_model(settings)

    def make(ready, used, detail):
        value = {'ready': bool(ready), 'engine': used, 'detail': detail,
                 'base': base, 'model': model_name, 'model_path': model,
                 'runtime': bool(exe)}
        _STATUS_CACHE.update(key=key, at=now, value=value)
        return value

    if engine == 'bundled':
        if _server_alive():
            return make(True, 'bundled', 'المحرك المدمج شغّال الآن.')
        if exe and model:
            return make(True, 'bundled', 'جاهز — يشغّل الموديل عند أول رسالة.')
        return make(False, 'bundled',
                    'ناقص: %s' % ('الموديل' if exe else 'محرك llama.cpp'))

    if engine == 'ollama':
        if _models_ok(base, 1.2):
            return make(True, 'ollama', 'Ollama يعمل على هذا الجهاز.')
        return make(False, 'ollama', 'Ollama غير شغّال على %s' % base)

    if engine == 'server':
        if _models_ok(base, 1.2):
            return make(True, 'server', 'الخادم المحلي يعمل على هذا الجهاز.')
        return make(False, 'server', 'لا يوجد خادم محلي على %s' % base)

    # auto: المدمج أولًا (نفس ترتيب المحادثة)، ثم أي خادم محلي به موديل فعلي.
    if exe and model:
        return make(True, 'bundled', 'جاهز — يشغّل الموديل المدمج عند أول رسالة.')
    ids = _model_ids(base, 1.0)
    if ids:
        name = 'ollama' if ':11434' in base else 'server'
        return make(True, name, 'خادم محلي متاح: ' + ids[0][:60])
    if base.rstrip('/') != DEFAULT_SERVER_BASE:
        ids = _model_ids(DEFAULT_SERVER_BASE, 0.8)
        if ids:
            return make(True, 'server', 'خادم محلي متاح: ' + ids[0][:60])
    return make(False, 'coach', 'لا يوجد موديل محلي؛ سيعمل المدرّب الداخلي فقط.')


def ready(settings, refresh=False):
    try:
        return bool(status(settings, refresh).get('ready'))
    except Exception:
        return False


def status_text(settings):
    st = status(settings)
    if st['ready']:
        return 'جاهز ✓ (%s) — %s' % (
            {'bundled': 'مدمج', 'ollama': 'Ollama', 'server': 'خادم محلي'}
            .get(st['engine'], st['engine']), st['detail'])
    return st['detail']


# ---------------------------------------------------------------- المحادثة
def _assert_local(base):
    if not is_local_url(base):
        raise ValueError('الرابط ليس محليًا: %s' % base)


def chat(settings, messages, timeout=CHAT_TIMEOUT, context=None):
    """يرجع (نص, None) أو (None, رسالة_خطأ). لا يتصل بأي خدمة خارج الجهاز."""
    engine = normalize_engine(settings.get('ai_engine'))
    base, configured = _engine_base_model(settings)
    errors = []

    # نفس ترتيب status: المدمج، ثم الخادم المضبوط، ثم LM Studio الافتراضي في وضع auto.
    attempts = []
    if engine in ('auto', 'bundled'):
        attempts.append(('bundled', None, None))
    if engine in ('auto', 'ollama', 'server'):
        attempts.append(('http', base, configured))
        if engine == 'auto' and base.rstrip('/') != DEFAULT_SERVER_BASE:
            attempts.append(('http', DEFAULT_SERVER_BASE, configured))

    for kind, url, wanted in attempts:
        if kind == 'bundled':
            url, err = _start_bundled(settings)
            model_name = 'local'
        else:
            ids = _model_ids(url, 0.8)
            if not ids:
                label = 'Ollama' if ':11434' in url else 'خادم محلي'
                errors.append('%s غير متاح على %s' % (label, url))
                continue
            # إن لم يكن المطلوب موجودًا نستخدم أول موديل متاح بدل الفشل.
            model_name = wanted if wanted in ids else ids[0]
            err = None
        if err:
            errors.append(err)
            continue
        if not url:
            continue
        try:
            _assert_local(url)
            obj = _http_json(url.rstrip('/') + '/chat/completions', {
                'model': model_name,
                'messages': messages,
                'temperature': float(settings.get('ai_temperature', 0.5) or 0.5),
                'max_tokens': MAX_OUTPUT_TOKENS,
                'stream': False,
                # يمنع موديلات Qwen3/3.5 من حرق الرد في التفكير الصامت
                'chat_template_kwargs': {'enable_thinking': False},
            }, timeout=timeout)
            text = ((obj.get('choices') or [{}])[0].get('message') or {}).get('content') or ''
            text = text.strip()
            if text:
                return text, None
            errors.append('الرد جاء فاضيًا.')
        except urllib.error.HTTPError as e:
            detail = ''
            try:
                detail = e.read().decode('utf-8', 'replace')[:300]
            except Exception:
                pass
            errors.append('خطأ من الخادم المحلي (%d): %s' % (e.code, detail))
        except urllib.error.URLError as e:
            errors.append('تعذر الوصول للمحرك المحلي (%s).' % getattr(e, 'reason', e))
        except Exception as e:
            core.log_error('local_ai.chat: %r' % e)
            errors.append('خطأ غير متوقع في المحرك المحلي.')

    if context is not None:
        import coach
        last = ''
        for msg in reversed(messages):
            if msg.get('role') == 'user':
                last = str(msg.get('content') or '')
                break
        if last:
            return coach.respond(last, context), None
    return None, ('المحرك المحلي غير جاهز. ' + ' '.join(errors))[-500:]


def test(settings, timeout=180):
    """اختبار حقيقي: يشغّل المحرك إن لزم ويسأل سؤالًا قصيرًا."""
    return chat(settings, [
        {'role': 'system', 'content': 'أجب بكلمة واحدة فقط: جاهز'},
        {'role': 'user', 'content': 'اختبار'},
    ], timeout=timeout)


# ---------------------------------------------------------------- إيقاف
def shutdown():
    global _PROC
    with _LOCK:
        proc, _PROC = _PROC, None
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except Exception:
                    proc.kill()
        except Exception:
            pass


atexit.register(shutdown)
