# -*- coding: utf-8 -*-
"""فحص بصري آلي: يفتح الواجهات، يلتقط صورًا، ويتحقق من أساسيات الحركة والمؤقت."""
import os
import sys
import traceback

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.chdir(BASE)

from PIL import ImageGrab
import winapi
import pet as petmod

SHOTS = os.path.join(BASE, 'docs', 'shots')
os.makedirs(SHOTS, exist_ok=True)
errors = []


def shot(widget, name, pad=6):
    try:
        widget.update_idletasks()
        x = max(0, widget.winfo_rootx() - pad)
        y = max(0, widget.winfo_rooty() - pad)
        w = widget.winfo_width() + pad * 2
        h = widget.winfo_height() + pad * 2
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
        img.save(os.path.join(SHOTS, name + '.png'))
        print('shot', name, img.size)
    except Exception as e:
        errors.append('shot %s: %r' % (name, e))
        print('SHOT FAIL', name, e)


def shot_union(widgets, name, pad=10):
    try:
        xs, ys, xe, ye = [], [], [], []
        for w in widgets:
            w.update_idletasks()
            xs.append(w.winfo_rootx())
            ys.append(w.winfo_rooty())
            xe.append(w.winfo_rootx() + w.winfo_width())
            ye.append(w.winfo_rooty() + w.winfo_height())
        x, y = max(0, min(xs) - pad), max(0, min(ys) - pad)
        img = ImageGrab.grab(bbox=(x, y, max(xe) + pad, max(ye) + pad), all_screens=True)
        img.save(os.path.join(SHOTS, name + '.png'))
        print('shot', name, img.size)
    except Exception as e:
        errors.append('shot %s: %r' % (name, e))
        print('SHOT FAIL', name, e)


class FakeEvent:
    def __init__(self, x, y):
        self.x_root = x
        self.y_root = y


def run():
    winapi.set_dpi_aware()
    p = petmod.Pet()
    p.S['first_run'] = False

    def at(ms, fn):
        p.root.after(ms, fn)

    def s1():
        p.say('هلا! أنا الفخم الصغير.\nاضغط عليّ تفتح لوحة الأوامر، وكلك يمين للإعدادات.',
              'smile', timeout=30)
    at(700, s1)
    at(1200, lambda: shot_union([p.root, p.bubble.win], '01-pet-bubble'))

    def s2():
        p.say('أسكّر كروم؟', 'think',
              [('نعم', lambda: None), ('لا', lambda: None)], timeout=None)
    at(1400, s2)
    at(1900, lambda: shot(p.bubble.win, '02-bubble-choices'))

    def s3():
        p.panel.show()
        p.panel.add('bot', 'هلا! اكتب لي أي أمر وأنا أنفذه.\nجرّب: افتح كروم، مؤقت 25، ارفع الصوت.')
        p.panel.add('me', 'مؤقت 25')
        p.panel.add('bot', 'بدأت مؤقت المذاكرة 25 دقيقة. ركّز!')
        p.panel.set_status('جاهز')
    at(2200, s3)
    at(2700, lambda: shot(p.panel.win, '03-panel'))

    def s4():
        p.start_focus(25)
        p.panel.hide()
        p.bubble.hide()
    at(3000, s4)
    at(3400, lambda: shot(p.root, '04-timer'))

    def s5():
        p.start_break(5)
    at(3600, s5)
    at(3800, lambda: shot(p.root, '05-break'))

    def s6():
        p.stop_timer()
        p.open_settings()
    at(4000, s6)

    def check_settings():
        try:
            w = p.settings.win
            w.update_idletasks()
            print('settings mapped', w.winfo_ismapped(), 'pos', w.winfo_rootx(),
                  w.winfo_rooty(), 'size', w.winfo_width(), w.winfo_height(),
                  'topmost', w.attributes('-topmost'))
            assert w.winfo_ismapped(), 'نافذة الإعدادات غير ظاهرة'
        except Exception:
            errors.append('settings: ' + traceback.format_exc())
    at(5000, check_settings)
    at(6000, lambda: shot(p.settings.win, '06-settings-general'))

    def tabs():
        try:
            for _i, (tab, name) in enumerate((('study', '07-settings-study'),
                                             ('monitor', '08-settings-monitor'),
                                             ('ai', '09-settings-ai'),
                                             ('about', '10-settings-about'))):
                p.settings.show_tab(tab)
                p.settings.win.update_idletasks()
                shot(p.settings.win, name)
        except Exception:
            errors.append(traceback.format_exc())
    at(6200, tabs)

    def scrolled_shots():
        try:
            for tab, name in (('monitor', '11-settings-monitor-bottom'),
                              ('about', '12-settings-about-bottom')):
                p.settings.show_tab(tab)
                p.settings._canvases[tab].yview_moveto(1.0)
                p.settings.win.update()
                shot(p.settings.win, name)
        except Exception:
            errors.append(traceback.format_exc())
    at(6400, scrolled_shots)

    # اختبار السحب والالتصاق بالأرض
    def drag_test():
        try:
            a = p._area()
            start = (p.x, p.y)
            dx = -220 if p.x > p.sw / 2 else 220
            p.on_press(FakeEvent(int(p.x + 20), int(p.y + 40)))
            p.on_motion(FakeEvent(int(p.x + dx / 2), int(p.y - 120)))
            p.on_motion(FakeEvent(int(p.x + dx), int(p.y - 220)))
            moved = (p.x, p.y)
            p.on_release(FakeEvent(int(p.x + dx), int(p.y - 220)))
            ground = a[3] - p.PH
            print('drag start', start, 'moved', moved, 'landed', (p.x, p.y), 'ground', ground)
            assert abs(p.y - ground) < 2, 'لم يلتصق بالأرض بعد السحب'
            assert p.x != start[0], 'لم يتحرك'
        except Exception:
            errors.append('drag: ' + traceback.format_exc())
    at(7200, drag_test)

    def finish():
        try:
            p.settings.hide()
            p.shutdown()
        except Exception:
            errors.append(traceback.format_exc())
    at(10000, finish)

    p.root.mainloop()
    if errors:
        print('ERRORS:')
        for e in errors:
            print(e)
        sys.exit(1)
    print('SMOKE OK')


if __name__ == '__main__':
    try:
        run()
    except Exception:
        print(traceback.format_exc())
        sys.exit(1)
