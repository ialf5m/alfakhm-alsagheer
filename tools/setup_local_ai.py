# -*- coding: utf-8 -*-
"""تجهيز الذكاء الاصطناعي المحلي من الطرفية (بدون واجهة).

أمثلة:
  python tools/setup_local_ai.py --check
  python tools/setup_local_ai.py --model qwen2.5-1.5b
  python tools/setup_local_ai.py --ask "أعطني خطة مذاكرة"
"""
import argparse
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import brain
import core
import local_ai


def make_progress(quiet=False):
    state = {'phase': None}

    def progress(phase, done, total):
        if quiet:
            return
        if phase != state['phase']:
            state['phase'] = phase
            sys.stdout.write('\n[%s] ' % phase)
        if total:
            pct = int(done * 100 / total)
            sys.stdout.write('\r[%s] %3d%%  %s / %s' % (
                phase, pct, local_ai._mb(done), local_ai._mb(total)))
        else:
            sys.stdout.write('\r[%s] …' % phase)
        sys.stdout.flush()
    return progress


def main(argv=None):
    ap = argparse.ArgumentParser(description='تجهيز محرك الذكاء الاصطناعي المحلي')
    ap.add_argument('--check', action='store_true', help='عرض الحالة فقط')
    ap.add_argument('--model', choices=sorted(local_ai.MODEL_PRESETS),
                    default=local_ai.DEFAULT_MODEL_KEY, help='الموديل المطلوب')
    ap.add_argument('--engine', choices=local_ai.ENGINES, default='bundled',
                    help='المحرك (الافتراضي: مدمج)')
    ap.add_argument('--ask', metavar='نص', help='إرسال سؤال تجريبي بعد التجهيز')
    ap.add_argument('--runtime-only', action='store_true', help='تنزيل محرك llama.cpp فقط')
    ap.add_argument('--silent', action='store_true', help='بلا شريط تقدّم')
    args = ap.parse_args(argv)

    settings = brain.load_settings(core.DATA_DIR)
    settings['ai_enabled'] = True
    settings['ai_provider'] = 'local'
    settings['ai_engine'] = local_ai.normalize_engine(args.engine)
    settings['ai_model_key'] = args.model

    if args.check:
        st = local_ai.status(settings, refresh=True)
        print('المحرك     : %s' % st['engine'])
        print('جاهز       : %s' % ('نعم' if st['ready'] else 'لا'))
        print('التفاصيل   : %s' % st['detail'])
        print('الموديل     : %s' % (st.get('model_path') or 'غير موجود'))
        print('محرك llama : %s' % local_ai.find_server_exe())
        print('مجلد النماذج: %s' % local_ai.MODELS_DIR)
        print('مجلد التشغيل: %s' % local_ai.RUNTIME_DIR)
        return 0 if st['ready'] else 2

    progress = make_progress(args.silent)
    try:
        if args.runtime_only:
            exe = local_ai.install_runtime(progress=progress)
            print('\nتم تجهيز llama-server: %s' % exe)
        else:
            exe, model = local_ai.install(settings, progress=progress)
            print('\nالمحرك : %s' % exe)
            print('الموديل : %s' % model)
        brain.save_settings(core.DATA_DIR, brain.normalize_settings(settings))
        st = local_ai.status(settings, refresh=True)
        print('الحالة  : %s' % local_ai.status_text(settings))
        if not st['ready']:
            return 2
    except local_ai.Cancelled:
        print('\nأُلغي التجهيز.')
        return 1
    except Exception as e:
        print('\nتعذر التجهيز: %s' % e)
        return 1

    if args.ask:
        print('\nسؤال: %s' % args.ask)
        text, err = local_ai.chat(settings, [
            {'role': 'system', 'content': 'أنت مدرّب مذاكرة عربي. أجب باختصار.'},
            {'role': 'user', 'content': args.ask},
        ], timeout=240)
        print('الرد: %s' % (text or ('خطأ: %s' % err)))
        return 0 if text else 1
    local_ai.shutdown()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
