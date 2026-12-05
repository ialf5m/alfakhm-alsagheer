# -*- coding: utf-8 -*-
"""دوال ويندوز. على غير ويندوز تعمل كنسخ آمنة حتى لا يتعطل شيء."""
import os
import sys
import json
import time
import ctypes
import subprocess
import datetime

import core
import brain

IS_WIN = os.name == 'nt'
NO_WINDOW = 0x08000000
NEW_CONSOLE = 0x00000010

if IS_WIN:
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    class POINT(ctypes.Structure):
        _fields_ = [('x', wintypes.LONG), ('y', wintypes.LONG)]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.DWORD),
                    ('rcMonitor', wintypes.RECT),
                    ('rcWork', wintypes.RECT),
                    ('dwFlags', wintypes.DWORD)]

    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                   wintypes.WPARAM, wintypes.LPARAM]
    user32.MonitorFromPoint.argtypes = [POINT, wintypes.DWORD]
    user32.MonitorFromPoint.restype = wintypes.HANDLE
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.GetLastError.restype = wintypes.DWORD
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD,
                                   ctypes.c_size_t]
    try:
        ctypes.windll.shcore.GetDpiForMonitor.argtypes = [
            wintypes.HANDLE, ctypes.c_int,
            ctypes.POINTER(wintypes.UINT), ctypes.POINTER(wintypes.UINT)]
    except Exception:
        pass

MONITOR_DEFAULTTONEAREST = 2
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN = 76, 77
SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 78, 79


def set_dark_titlebar(window):
    """يطلب من DWM عرض إطار النافذة بلون داكن ليتناسق مع الواجهة."""
    if not IS_WIN:
        return False
    try:
        hwnd = window.winfo_id()
        value = ctypes.c_int(1)
        dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute
        dwm.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        dwm.restype = wintypes.HRESULT
        for attribute in (20, 19):
            if dwm(hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                return True
    except Exception:
        pass
    return False


def set_dpi_aware():
    """وعي DPI لكل شاشة (Per-Monitor V2) مع بدائل للإصدارات الأقدم."""
    if not IS_WIN:
        return
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass


def dpi_scale(x=None, y=None):
    """مقياس DPI (1.0 = 96dpi) للشاشة التي تحتوي النقطة."""
    if not IS_WIN:
        return 1.0
    try:
        hmon = _monitor_from_point(x, y)
        dx, dy = wintypes.UINT(0), wintypes.UINT(0)
        if ctypes.windll.shcore.GetDpiForMonitor(hmon, 0, ctypes.byref(dx), ctypes.byref(dy)) == 0:
            return max(1.0, dx.value / 96.0)
    except Exception:
        pass
    try:
        dc = user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(dc, 88)  # LOGPIXELSX
        user32.ReleaseDC(0, dc)
        return max(1.0, dpi / 96.0)
    except Exception:
        return 1.0


def _monitor_from_point(x=None, y=None):
    if x is None or y is None:
        x = user32.GetSystemMetrics(0) // 2
        y = user32.GetSystemMetrics(1) // 2
    return user32.MonitorFromPoint(POINT(int(x), int(y)), MONITOR_DEFAULTTONEAREST)


def _monitor_info(hmon):
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
        r = mi.rcWork
        return (r.left, r.top, r.right, r.bottom)
    return None


def work_area(default):
    """(left, top, right, bottom) للمساحة المتاحة على الشاشة الأساسية."""
    if IS_WIN:
        try:
            r = wintypes.RECT()
            if user32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0):
                return (r.left, r.top, r.right, r.bottom)
        except Exception:
            pass
    return default


def monitor_work_area(x=None, y=None, default=None):
    """مساحة العمل للشاشة التي تحتوي النقطة (بدون شريط المهام)."""
    if not IS_WIN:
        return default or (0, 0, 1920, 1080)
    try:
        area = _monitor_info(_monitor_from_point(x, y))
        if area:
            return area
    except Exception:
        pass
    return work_area(default or (0, 0, 1920, 1080))


def virtual_screen():
    """حدود كل الشاشات (left, top, width, height)."""
    if not IS_WIN:
        return (0, 0, 1920, 1080)
    try:
        return (user32.GetSystemMetrics(SM_XVIRTUALSCREEN),
                user32.GetSystemMetrics(SM_YVIRTUALSCREEN),
                user32.GetSystemMetrics(SM_CXVIRTUALSCREEN),
                user32.GetSystemMetrics(SM_CYVIRTUALSCREEN))
    except Exception:
        return (0, 0, 1920, 1080)


def get_foreground():
    if not IS_WIN:
        return None
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        buf = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, buf, 512)
        exe = ''
        h = kernel32.OpenProcess(0x1000, False, pid.value)
        if h:
            size = wintypes.DWORD(1024)
            path = ctypes.create_unicode_buffer(1024)
            if kernel32.QueryFullProcessImageNameW(h, 0, path, ctypes.byref(size)):
                exe = os.path.basename(path.value).lower()
            kernel32.CloseHandle(h)
        return {'hwnd': hwnd, 'pid': pid.value, 'exe': exe, 'title': buf.value.lower()}
    except Exception:
        return None


def is_fullscreen(hwnd=None):
    """هل النافذة الأمامية تغطي شاشتها بالكامل (لعبة/فيديو)؟"""
    if not IS_WIN:
        return False
    try:
        hwnd = hwnd or user32.GetForegroundWindow()
        if not hwnd:
            return False
        r = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
            return False
        hmon = user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            return False
        m = mi.rcMonitor
        return (r.left <= m.left and r.top <= m.top and
                r.right >= m.right and r.bottom >= m.bottom and
                (r.right - r.left) >= (m.right - m.left) and
                (r.bottom - r.top) >= (m.bottom - m.top))
    except Exception:
        return False


def minimize(hwnd):
    if IS_WIN and hwnd:
        try:
            user32.ShowWindow(hwnd, 6)
        except Exception:
            pass


def close_window(hwnd):
    """Ask Windows to close one window without terminating its whole app."""
    if not IS_WIN or not hwnd:
        return False, 'unsupported or invalid window'
    try:
        if user32.PostMessageW(hwnd, 0x0010, 0, 0):  # WM_CLOSE
            return True, ''
        return False, 'WM_CLOSE failed'
    except Exception as e:
        return False, str(e)


def terminate_process(pid, tree=True):
    """Force-close one foreground app process, optionally including its children."""
    if not IS_WIN:
        return False, 'unsupported'
    try:
        pid = int(pid)
        if pid <= 0:
            return False, 'invalid process id'
        args = ['taskkill', '/PID', str(pid), '/F']
        if tree:
            args.append('/T')
        r = subprocess.run(args, capture_output=True, creationflags=NO_WINDOW,
                           timeout=10)
        out = (r.stdout or b'').decode('utf-8', 'ignore').strip()
        if not out:
            out = (r.stderr or b'').decode('utf-8', 'ignore').strip()
        return r.returncode == 0, out
    except Exception as e:
        return False, str(e)


def focus_window(hwnd):
    if IS_WIN and hwnd:
        try:
            user32.ShowWindow(hwnd, 9)
            user32.SetForegroundWindow(hwnd)
        except Exception:
            pass


def _tap(*vks):
    if not IS_WIN:
        return
    for vk in vks:
        user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        user32.keybd_event(vk, 0, 2, 0)


def volume(direction, steps=5):
    if not IS_WIN:
        return
    vk = {'up': 0xAF, 'down': 0xAE, 'mute': 0xAD}[direction]
    for _ in range(1 if direction == 'mute' else max(1, int(steps))):
        _tap(vk)


def media(what):
    if not IS_WIN:
        return
    _tap({'playpause': 0xB3, 'next': 0xB0, 'prev': 0xB1}[what])


def show_desktop():
    _tap(0x5B, 0x44)  # Win + D


def lock():
    if IS_WIN:
        user32.LockWorkStation()


def power(action):
    if not IS_WIN:
        return
    if action == 'shutdown':
        subprocess.Popen(['shutdown', '/s', '/t', '30'], creationflags=NO_WINDOW)
    elif action == 'restart':
        subprocess.Popen(['shutdown', '/r', '/t', '30'], creationflags=NO_WINDOW)
    elif action == 'cancel':
        subprocess.Popen(['shutdown', '/a'], creationflags=NO_WINDOW)
    elif action == 'sleep':
        subprocess.Popen(['rundll32.exe', 'powrprof.dll,SetSuspendState', '0,1,0'],
                         creationflags=NO_WINDOW)


def beep():
    try:
        import winsound
        winsound.MessageBeep()
    except Exception:
        pass


def startfile(path):
    if IS_WIN:
        os.startfile(path)  # noqa
    else:
        subprocess.Popen(['xdg-open', path])


def launch(spec):
    """spec من جدول BUILTIN: 'calc.exe' | 'console:cmd.exe' | 'uri:ms-settings:'"""
    if spec.startswith('uri:'):
        startfile(spec[4:])
    elif spec.startswith('console:'):
        subprocess.Popen([spec[8:]], creationflags=NEW_CONSOLE if IS_WIN else 0)
    else:
        subprocess.Popen([spec])


def run_target(target):
    """يشغّل أمر مخصص من settings.json (ملف/برنامج/رابط/مجلد)."""
    if target.lower().startswith(('http://', 'https://')):
        import webbrowser
        webbrowser.open(target)
    else:
        startfile(target)


def taskkill(exe, force=False):
    if not IS_WIN:
        return False, 'unsupported'
    args = ['taskkill', '/IM', exe]
    if force:
        args.append('/F')
    try:
        r = subprocess.run(args, capture_output=True, creationflags=NO_WINDOW,
                           timeout=10)
        out = (r.stdout or b'').decode('utf-8', 'ignore').strip()
        if not out:
            out = (r.stderr or b'').decode('utf-8', 'ignore').strip()
        return r.returncode == 0, out
    except Exception as e:
        return False, str(e)


def screenshot():
    from PIL import ImageGrab
    folder = os.path.join(os.path.expanduser('~'), 'Pictures', 'AlFakhm')
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'shot_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S') + '.png')
    try:
        img = ImageGrab.grab(all_screens=True)
    except TypeError:
        img = ImageGrab.grab()
    img.save(path)
    return path


# ------------------------------------------------ التشغيل مع ويندوز
RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
RUN_NAME = core.APP_ID


def startup_command():
    if getattr(sys, 'frozen', False):
        return '"%s"' % sys.executable
    pyw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    if not os.path.exists(pyw):
        pyw = sys.executable
    return '"%s" "%s"' % (pyw, os.path.join(core.BASE, 'pet.py'))


def startup_value():
    if not IS_WIN:
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            try:
                return winreg.QueryValueEx(k, RUN_NAME)[0]
            except FileNotFoundError:
                return None
    except Exception:
        return None


def startup_enabled():
    return bool(startup_value())


def _set_startup_value(value):
    if not IS_WIN:
        return False, 'unsupported'
    try:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                                winreg.KEY_SET_VALUE) as k:
            if value is None:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
            else:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, value)
        return True, ''
    except Exception as e:
        return False, str(e)


def set_startup(enable):
    return _set_startup_value(startup_command() if enable else None)


def restore_startup(value):
    return _set_startup_value(value)


# ------------------------------------------------ قوائم التطبيقات المثبتة
_sm = None
_store = None
_running = (0.0, [])


def start_menu_items():
    global _sm
    if _sm is None:
        items = []
        roots = [os.path.join(os.environ.get('ProgramData', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs'),
                 os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs')]
        for r in roots:
            for dp, _dn, fn in os.walk(r):
                for f in fn:
                    if f.lower().endswith(('.lnk', '.url', '.appref-ms')):
                        items.append((brain.key(os.path.splitext(f)[0]), os.path.join(dp, f)))
        _sm = items
    return _sm


def store_apps():
    """تطبيقات متجر مايكروسوفت وغيرها عبر Get-StartApps."""
    global _store
    if _store is None:
        _store = []
        if IS_WIN:
            try:
                cmd = ('[Console]::OutputEncoding=[Text.Encoding]::UTF8; '
                       'Get-StartApps | ConvertTo-Json -Compress')
                r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                                   capture_output=True, timeout=25, creationflags=NO_WINDOW)
                data = json.loads(r.stdout.decode('utf-8', 'ignore') or '[]')
                _store = [data] if isinstance(data, dict) else list(data)
            except Exception:
                _store = []
    return _store


def launch_store_app(appid):
    subprocess.Popen(['explorer.exe', 'shell:AppsFolder\\' + appid])


def running_apps(force=False):
    """أسماء العمليات التي لها نافذة ظاهرة (لاختيار تطبيقات المراقبة)."""
    global _running
    now = time.time()
    if not force and now - _running[0] < 20:
        return list(_running[1])
    apps = []
    if IS_WIN:
        try:
            cmd = ("Get-Process | Where-Object { $_.MainWindowTitle -ne '' } | "
                   "Select-Object -ExpandProperty ProcessName -Unique | ConvertTo-Json -Compress")
            r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                               capture_output=True, timeout=15, creationflags=NO_WINDOW)
            data = json.loads(r.stdout.decode('utf-8', 'ignore') or '[]')
            if isinstance(data, str):
                data = [data]
            apps = sorted({(x if x.lower().endswith('.exe') else x + '.exe')
                           for x in data if x})
        except Exception:
            apps = []
    _running = (now, apps)
    return list(apps)


# ------------------------------------------------ نسخة واحدة
_mutex = None


def single_instance(name=None):
    """يرجع True إذا كنا أول نسخة، False إذا كان البرنامج شغالًا."""
    global _mutex
    if not IS_WIN:
        return True
    try:
        name = name or ('Global\\' + core.APP_ID)
        _mutex = kernel32.CreateMutexW(None, False, name)
        return kernel32.GetLastError() != 183
    except Exception:
        return True
