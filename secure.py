# -*- coding: utf-8 -*-
"""تشفير مفتاح الـAPI عبر Windows DPAPI (مرتبط بحساب المستخدم)."""
import os
import base64
import ctypes
from ctypes import wintypes

IS_WIN = os.name == 'nt'
PREFIX = 'dpapi:'


class DATA_BLOB(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD),
                ('pbData', ctypes.POINTER(ctypes.c_char))]


def _blob(data):
    buf = ctypes.create_string_buffer(data, len(data))
    return DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def _bytes(blob):
    return ctypes.string_at(blob.pbData, blob.cbData)


def protect(text):
    """يرجع نصًا مشفرًا 'dpapi:...' أو None عند الفشل."""
    if not IS_WIN or not text:
        return None
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        crypt32.CryptProtectData.argtypes = [
            ctypes.POINTER(DATA_BLOB), wintypes.LPCWSTR,
            ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p,
            wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
        data = text.encode('utf-8')
        out = DATA_BLOB()
        # CRYPTPROTECT_UI_FORBIDDEN = 1
        ok = crypt32.CryptProtectData(ctypes.byref(_blob(data)), 'AlfakhmAlSagheer',
                                      None, None, None, 1, ctypes.byref(out))
        if not ok:
            return None
        raw = _bytes(out)
        kernel32.LocalFree(out.pbData)
        return PREFIX + base64.b64encode(raw).decode('ascii')
    except Exception:
        return None


def unprotect(value):
    """يفك تشفير 'dpapi:...' ويرجع النص، أو النص كما هو إن لم يكن مشفرًا."""
    if not value:
        return ''
    if not value.startswith(PREFIX):
        return value
    if not IS_WIN:
        return ''
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        crypt32.CryptUnprotectData.argtypes = [
            ctypes.POINTER(DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR),
            ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p,
            wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
        raw = base64.b64decode(value[len(PREFIX):])
        out = DATA_BLOB()
        ok = crypt32.CryptUnprotectData(ctypes.byref(_blob(raw)), None, None,
                                        None, None, 1, ctypes.byref(out))
        if not ok:
            return ''
        data = _bytes(out)
        kernel32.LocalFree(out.pbData)
        return data.decode('utf-8', 'replace')
    except Exception:
        return ''


def save_key(settings, key):
    """يخزن المفتاح مشفرًا داخل الإعدادات. يرجع True إذا نجح التشفير."""
    key = (key or '').strip()
    if not key:
        settings['ai_api_key'] = ''
        settings['ai_key_protected'] = False
        return True
    enc = protect(key)
    if enc:
        settings['ai_api_key'] = enc
        settings['ai_key_protected'] = True
        return True
    settings['ai_api_key'] = key
    settings['ai_key_protected'] = False
    return False


def get_key(settings):
    return unprotect(settings.get('ai_api_key', ''))


def has_key(settings):
    return bool(get_key(settings))
