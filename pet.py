# -*- coding: utf-8 -*-
"""الفخم الصغير — رفيق مذاكرة على سطح المكتب (ويندوز 11)."""
import os
import time
import math
import random
import queue
import shutil
import datetime
import uuid
import threading
import traceback
import webbrowser
from urllib.parse import quote

import core
import brain
import coach
import winapi
import ai
import local_ai
import planner

try:
    import tkinter as tk
    from tkinter import messagebox, simpledialog
    from tkinter import font as tkfont
    from PIL import Image, ImageTk, ImageOps, ImageDraw, ImageFilter
except Exception as e:  # نقص مكتبة غالباً
    core.fatal('ما قدر يشتغل %s:\n%s\n\nشغّل ملف install.bat أولاً.' % (core.APP_NAME, e))

RES = getattr(Image, 'Resampling', Image).LANCZOS

KEY = core.KEY
KEY_RGB = tuple(int(KEY[i:i + 2], 16) for i in (1, 3, 5))
BG, BG2, BG3 = core.BG, core.BG2, core.BG3
GREEN, GREEN_L, GREEN_D = core.GREEN, core.GREEN_L, core.GREEN_D
AMBER, RED = core.AMBER, core.RED
TXT, MUTED, BORDER = core.TXT, core.MUTED, core.BORDER
FONT = core.FONT
NAME = core.APP_NAME
FACES = ['smile', 'laugh', 'angry', 'surprised', 'think',
         'serious', 'tired', 'wink', 'confused', 'cry', 'shy',
         'dizzy', 'sweat', 'cool', 'sleepy']
POSE_BY_FACE = {
    'angry': 'sheet_a19', 'cry': 'sheet_a18', 'sad': 'sheet_a18',
    'laugh': 'sheet_a22', 'wink': 'sheet_a20', 'surprised': 'sheet_a16',
    'shock': 'sheet_a16', 'think': 'sheet_a14', 'confused': 'sheet_a14',
    'serious': 'sheet_a14', 'tired': 'sheet_a21', 'sleepy': 'sheet_a08',
    'cool': 'sheet_a20', 'shy': 'sheet_a17',
}
NAGS = ['يلا ذاكر!', 'رجّع لمذاكرتك', 'ما خلصت مذاكرتك لسا!', 'كفاية، ارجع للدفتر']
STRICT_NAGS = [
    'أغلقت «%s» فورًا. ارجع للمذاكرة وأكمل هدفك.',
    '«%s» خارج قائمة المسموح وأُغلق أثناء المؤقت. ارجع لدرسك.',
    'هذا وقت المذاكرة؛ تم إغلاق «%s». ركّز الآن.',
    'أغلقت «%s». تابع جلستك.',
]
TICK_MS = 16


def _round_rect(c, x1, y1, x2, y2, r, **kw):
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
           x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, splinesteps=24, **kw)


# ======================================================================= الفقاعة
class Bubble:
    """فقاعة كلام مرسومة على Canvas (زوايا دائرية + مؤشر)."""

    def __init__(self, pet):
        self.pet = pet
        self.win = tk.Toplevel(pet.root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes('-topmost', True)
        self.win.config(bg=KEY)
        try:
            self.win.attributes('-transparentcolor', KEY)
        except tk.TclError:
            pass
        self.c = tk.Canvas(self.win, bg=KEY, highlightthickness=0, bd=0)
        self.c.pack()
        self.job = None
        self.shown = False
        self.sticky = False
        self.choices = []
        self._w = 0
        self._h = 0

    def show(self, text, face='smile', choices=None, timeout=6):
        p = self.pet
        if self.job:
            try:
                self.win.after_cancel(self.job)
            except Exception:
                pass
            self.job = None
        self.c.delete('all')
        self.choices = list(choices or [])
        self.sticky = bool(choices)

        sc = p.scale
        pad = int(14 * sc)
        av = int(46 * sc)
        maxw = int(360 * sc)
        gap = int(9 * sc)
        text_w = maxw - pad * 2
        clock_font = (FONT, max(8, int(round(8 * sc))))
        name_font = (FONT, max(9, int(round(11 * sc))), 'bold')
        body_font = (FONT, max(10, int(round(12 * sc))), 'bold')
        button_font = (FONT, max(9, int(round(10 * sc))), 'bold')
        name_h = tkfont.Font(font=name_font).metrics('linespace')
        clock_h = tkfont.Font(font=clock_font).metrics('linespace')

        # نصوص مبدئية لقياس الارتفاع
        now = datetime.datetime.now()
        clock = '%d:%02d %s' % (now.hour % 12 or 12, now.minute,
                                'ص' if now.hour < 12 else 'م')
        head = self.c.create_text(0, 0, text=clock, fill=MUTED,
                                  font=clock_font, anchor='nw')
        name = self.c.create_text(0, 0, text=NAME, fill=GREEN_L,
                                  font=name_font, anchor='ne')
        body = self.c.create_text(0, 0, text=text, fill=TXT,
                                  font=body_font, width=text_w, anchor='ne',
                                  justify='right')
        bb = self.c.bbox(body) or (0, 0, text_w, 20)
        body_h = bb[3] - bb[1]
        header_h = max(av, int(36 * sc), name_h + clock_h + int(3 * sc))

        btn_h = max(int(30 * sc),
                    tkfont.Font(font=button_font).metrics('linespace') + int(8 * sc))
        btn_gap = int(7 * sc)
        btn_rows = 0
        btn_layout = []
        if self.choices:
            # نقيس الأزرار ونلفّها لسطر ثانٍ عند الحاجة
            row = []
            row_w = 0
            for label, cb in self.choices:
                tw = tkfont.Font(font=button_font).measure(label)
                w = tw + int(22 * sc)
                if row and row_w + w + btn_gap > text_w:
                    btn_layout.append(row)
                    row, row_w = [], 0
                row.append((label, cb, w))
                row_w += w + btn_gap
            if row:
                btn_layout.append(row)
            btn_rows = len(btn_layout)

        body_y = pad + header_h + int(8 * sc)
        h = body_y + body_h + int(10 * sc)
        if btn_rows:
            h += btn_rows * btn_h + (btn_rows - 1) * btn_gap + int(6 * sc)
        h += pad
        W = maxw
        H = h + int(12 * sc)   # مساحة المؤشر
        self._w, self._h = W, H
        self.c.config(width=W, height=H)

        # الخلفية + المؤشر
        bg_id = _round_rect(self.c, 1, 1, W - 1, h - 1, int(14 * sc),
                            fill=BG, outline=GREEN, width=2)
        ptr_x = W // 2
        ptr = self.c.create_polygon(ptr_x - int(9 * sc), h - 2,
                                    ptr_x + int(9 * sc), h - 2,
                                    ptr_x, h + int(9 * sc),
                                    fill=BG, outline=GREEN, width=2)
        self.c.tag_lower(bg_id)
        self.c.tag_lower(ptr)
        self.c.tag_raise(bg_id, ptr)

        # الرأس: الصورة يمين، بجانبها الاسم والوقت
        av_img = p.avatars.get(face, p.avatars.get('smile'))
        ax = W - pad - av // 2
        ay = pad + header_h // 2
        self.c.create_image(ax, ay, image=av_img)
        name_x = W - pad - av - gap
        self.c.coords(name, name_x, pad + int(1 * sc))
        self.c.coords(head, name_x, pad + name_h + int(2 * sc))
        self.c.itemconfig(head, anchor='ne')
        # النص تحت الرأس بعرض كامل
        self.c.coords(body, W - pad, body_y)

        # الأزرار (من اليمين لليسار)
        if btn_rows:
            y = body_y + body_h + int(10 * sc)
            for row in btn_layout:
                x = W - pad
                for label, cb, w in row:
                    x2, x1 = x, x - w
                    r = _round_rect(self.c, x1, y, x2, y + btn_h, int(8 * sc),
                                    fill=BG3, outline=GREEN_D, width=1)
                    t = self.c.create_text((x1 + x2) // 2, y + btn_h // 2,
                                           text=label, fill=GREEN_L,
                                           font=button_font)
                    for item in (r, t):
                        self.c.tag_bind(item, '<Button-1>',
                                        lambda e, cb=cb: self._pick(cb))
                        self.c.tag_bind(item, '<Enter>',
                                        lambda e, r=r: self.c.itemconfig(r, fill=GREEN_D))
                        self.c.tag_bind(item, '<Leave>',
                                        lambda e, r=r: self.c.itemconfig(r, fill=BG3))
                    x = x1 - btn_gap
                y += btn_h + btn_gap

        self.shown = True
        self.place()
        self.win.deiconify()
        self.win.lift()
        if timeout and not self.choices:
            self.job = self.win.after(int(timeout * 1000), self.hide)

    def _pick(self, cb):
        self.hide()
        if cb:
            try:
                cb()
            except Exception:
                core.log_error(traceback.format_exc())

    def hide(self):
        self.shown = False
        self.sticky = False
        self.choices = []
        try:
            self.win.withdraw()
        except Exception:
            pass

    def place(self):
        p = self.pet
        W, H = self._w, self._h
        area = winapi.monitor_work_area(int(p.x + p.PW / 2), int(p.y + p.PH / 2),
                                        default=(0, 0, p.sw, p.sh))
        head_y = p.y + p.PH - 4 - getattr(p, 'current_sprite_height', p.idle_h)
        bx = int(p.x + p.PW / 2 - W / 2)
        by = int(head_y - H + 14)
        bx = max(area[0] + 4, min(bx, area[2] - W - 4))
        by = max(area[1] + 4, min(by, area[3] - H - 4))
        self.win.geometry('+%d+%d' % (bx, by))


# ======================================================================= مؤقت الشاشة
class TimerOverlay:
    """مؤقت عائم أعلى منتصف الشاشة، يتمدد عند المرور أو النقر."""

    def __init__(self, pet):
        self.pet = pet
        self.win = tk.Toplevel(pet.root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes('-topmost', True)
        self.win.config(bg=KEY)
        try:
            self.win.attributes('-transparentcolor', KEY)
        except tk.TclError:
            pass
        self.c = tk.Canvas(self.win, bg=KEY, highlightthickness=0, bd=0)
        self.c.pack()
        self.expanded = False
        self.pinned = False
        self.visible = False
        self.kind = None
        self.remaining = 0
        self.detail = ''
        self._collapse_job = None
        self._dpi = None
        self._geometry = None
        self._timer_text = None
        for widget in (self.win, self.c):
            widget.bind('<Enter>', self._enter)
            widget.bind('<Leave>', self._leave)
            widget.bind('<Button-1>', self._toggle_pin)
        self._draw()

    def _dimensions(self):
        scale = max(0.75, float(self.pet.dpi or 1.0))
        return scale, int(232 * scale), int(54 * scale), int(324 * scale), int(106 * scale)

    def _draw(self):
        scale, compact_w, compact_h, expanded_w, expanded_h = self._dimensions()
        self._dpi = scale
        self._timer_text = self._format(self.remaining)
        w, h = (expanded_w, expanded_h) if self.expanded else (compact_w, compact_h)
        self._geometry = None
        self.c.delete('all')
        self.c.config(width=w, height=h)
        _round_rect(self.c, 1, 1, w - 1, h - 1, int(18 * scale),
                    fill=BG, outline=GREEN, width=max(1, int(2 * scale)))
        self.c.create_oval(int(12 * scale), int(20 * scale), int(20 * scale),
                           int(28 * scale), fill=GREEN_L, outline='')
        title = {'focus': 'مؤقت المذاكرة', 'break': 'مؤقت الاستراحة',
                 'reminder': 'منبه'}
        if self.expanded:
            self.c.create_text(w - int(17 * scale), int(20 * scale),
                               text=title.get(self.kind, 'المؤقت'),
                               fill=GREEN_L, font=(FONT, max(10, int(11 * scale)), 'bold'),
                               anchor='e')
            if self.detail:
                detail = self.detail.strip()
                if len(detail) > 38:
                    detail = detail[:37] + '…'
                self.c.create_text(w - int(17 * scale), int(45 * scale),
                                   text=detail, fill=TXT,
                                   font=(FONT, max(9, int(10 * scale))), anchor='e')
            self.c.create_text(w - int(17 * scale), int(78 * scale),
                               text='الوقت المتبقي', fill=MUTED,
                               font=(FONT, max(9, int(9 * scale))), anchor='e')
            self.c.create_text(int(17 * scale), int(78 * scale),
                               text=self._timer_text, fill=GREEN_L,
                               font=(FONT, max(13, int(16 * scale)), 'bold'), anchor='w')
        else:
            self.c.create_text(w - int(15 * scale), h // 2,
                               text=title.get(self.kind, 'المؤقت'),
                               fill=GREEN_L, font=(FONT, max(10, int(11 * scale)), 'bold'),
                               anchor='e')
            self.c.create_text(int(28 * scale), h // 2,
                               text=self._timer_text, fill=TXT,
                               font=(FONT, max(11, int(12 * scale)), 'bold'), anchor='w')

    @staticmethod
    def _format(seconds):
        seconds = max(0, int(seconds))
        hours, rem = divmod(seconds, 3600)
        minutes, seconds = divmod(rem, 60)
        if hours:
            return '%02d:%02d:%02d' % (hours, minutes, seconds)
        return '%02d:%02d' % (minutes, seconds)

    def _place(self):
        if not self.visible:
            return
        p = self.pet
        area = p._area()
        w, h = self.c.winfo_reqwidth(), self.c.winfo_reqheight()
        x = area[0] + max(0, (area[2] - area[0] - w) // 2)
        y = area[1] + int(12 * max(0.75, p.dpi or 1.0))
        geometry = '%dx%d+%d+%d' % (w, h, x, y)
        if geometry != self._geometry:
            self.win.geometry(geometry)
            self._geometry = geometry

    def update(self, kind=None, remaining=0, detail=''):
        if (not kind or self.pet.hidden_until or self.pet._fs_hidden
                or self.pet._closing):
            self.hide()
            return
        timer_text = self._format(remaining)
        scale = max(0.75, float(self.pet.dpi or 1.0))
        changed = (kind != self.kind or detail != self.detail
                   or self._dpi != scale or timer_text != self._timer_text)
        self.kind = kind
        self.remaining = max(0, int(remaining))
        self.detail = detail or ''
        if changed:
            self._draw()
        self.visible = True
        self._place()
        self.win.deiconify()
        self.win.lift()

    def _enter(self, _event=None):
        if self._collapse_job:
            try:
                self.win.after_cancel(self._collapse_job)
            except Exception:
                pass
            self._collapse_job = None
        if not self.expanded:
            self.expanded = True
            self._draw()
            self._place()

    def _leave(self, _event=None):
        if self.pinned or not self.expanded:
            return
        if self._collapse_job:
            try:
                self.win.after_cancel(self._collapse_job)
            except Exception:
                pass
        self._collapse_job = self.win.after(250, self._collapse)

    def _collapse(self):
        self._collapse_job = None
        if self.pinned or not self.expanded:
            return
        self.expanded = False
        self._draw()
        self._place()

    def _toggle_pin(self, _event=None):
        self.pinned = not self.pinned
        self.expanded = self.pinned
        self._draw()
        self._place()

    def hide(self):
        self.visible = False
        try:
            self.win.withdraw()
        except Exception:
            pass


# ======================================================================= لوحة الأوامر
class Panel:
    def __init__(self, pet):
        self.pet = pet
        self.shown = False
        w = self.win = tk.Toplevel(pet.root)
        w.withdraw()
        w.title(NAME)
        w.configure(bg=BG)
        w.attributes('-topmost', True)
        w.resizable(False, True)
        try:
            w.iconbitmap(os.path.join(core.ASSETS, 'icon.ico'))
        except Exception:
            pass
        w.protocol('WM_DELETE_WINDOW', self.hide)
        w.after_idle(lambda: winapi.set_dark_titlebar(w))

        head = tk.Frame(w, bg=BG2)
        head.pack(fill='x', padx=12, pady=12)
        self.avatar_lbl = tk.Label(head, image=pet.avatars['smile'], bg=BG2)
        self.avatar_lbl.pack(side='right', padx=(0, 10))
        info = tk.Frame(head, bg=BG2)
        info.pack(side='right', fill='x', expand=True)
        tk.Label(info, text=NAME, bg=BG2, fg=GREEN_L,
                 font=(FONT, 15, 'bold'), anchor='e').pack(fill='x')
        self.status_lbl = tk.Label(info, text='جاهز أساعدك', bg=BG2, fg=MUTED,
                                   font=(FONT, 9), anchor='e')
        self.status_lbl.pack(fill='x')
        self.ai_lbl = tk.Label(head, text='محلي', bg=BG3, fg=GREEN_L,
                               font=(FONT, 9, 'bold'), padx=10, pady=5)
        self.ai_lbl.pack(side='left')
        try:
            logo = Image.open(os.path.join(core.ASSETS, 'alf5m-logo.png')).convert('RGBA')
            logo.thumbnail((104, 58), RES)
            self.logo_photo = ImageTk.PhotoImage(logo)
            tk.Label(head, image=self.logo_photo, bg=BG2).pack(side='left', padx=(7, 0))
        except Exception:
            self.logo_photo = None

        self.log = tk.Text(w, width=52, height=16, bg=BG2, fg=TXT, bd=0, wrap='word',
                           font=(FONT, 11), padx=14, pady=12, state='disabled',
                           highlightthickness=1, highlightbackground=BORDER,
                           cursor='arrow')
        self.log.pack(padx=12, pady=(0, 8), fill='both', expand=True)
        self.log.tag_configure('me', justify='right', foreground=GREEN_L,
                               background=BG3, lmargin1=10, rmargin=10,
                               spacing1=9, spacing3=11)
        self.log.tag_configure('bot', justify='right', foreground=TXT,
                               background=BG2, lmargin1=10, rmargin=10,
                               spacing1=9, spacing3=11)
        self.log.tag_configure('sys', justify='center', foreground=MUTED,
                               spacing1=8, spacing3=8)
        self.log.tag_configure('err', justify='right', foreground=RED,
                               spacing1=6, spacing3=10)

        quick = tk.Frame(w, bg=BG)
        quick.pack(fill='x', padx=12, pady=(0, 6))
        quick_actions = (('مخططي الدراسي', pet.open_planner),
                         ('خطط لي', lambda: self.run('خطط لي')),
                         ('ابدأ التركيز', lambda: self.run('مؤقت')))
        for index, (label, action) in enumerate(quick_actions):
            quick.grid_columnconfigure(index, weight=1, uniform='quick-action')
            tk.Button(quick, text=label, command=action,
                      bg=BG3, fg=GREEN_L, activebackground=GREEN_D,
                      activeforeground='white', relief='flat', bd=0,
                      padx=8, pady=8, font=(FONT, 9, 'bold'),
                      cursor='hand2', highlightthickness=0).grid(
                          row=0, column=index, sticky='ew', padx=4)

        row = tk.Frame(w, bg=BG)
        row.pack(fill='x', padx=12, pady=(0, 4))
        self.entry = tk.Entry(row, font=(FONT, 12), bg=BG2, fg=MUTED,
                              insertbackground=GREEN_L, bd=0, justify='right',
                              highlightthickness=1, highlightbackground=BORDER,
                              highlightcolor=GREEN)
        self.entry.insert(0, 'اكتب رسالتك أو أمرك هنا...')
        self.entry.pack(side='right', fill='x', expand=True, ipady=9)
        self.entry.bind('<Return>', lambda e: self.submit())
        self.entry.bind('<Escape>', lambda e: self.hide())
        self.entry.bind('<FocusIn>', self._clear_placeholder)
        send = tk.Button(row, text='إرسال', command=self.submit, bg=GREEN,
                         fg='#05140b', activebackground=GREEN_L,
                         relief='flat', bd=0, padx=16, pady=9,
                         font=(FONT, 10, 'bold'), cursor='hand2')
        send.pack(side='right', padx=(0, 8))

        foot = tk.Frame(w, bg=BG)
        foot.pack(fill='x', padx=14, pady=(0, 10))
        tk.Label(foot, text='Enter للإرسال • Esc للإغلاق', bg=BG, fg=MUTED,
                 font=(FONT, 8), anchor='e').pack(side='right')
        tk.Button(foot, text='مسح المحادثة', command=self.clear, bg=BG2, fg=MUTED,
                  activebackground=BG3, relief='flat', bd=0, padx=8, pady=3,
                  font=(FONT, 8, 'bold'), cursor='hand2').pack(side='left')

        if self.pet.ai_history.messages:
            for message in self.pet.ai_history.messages:
                self.add('me' if message.get('role') == 'user' else 'bot',
                         message.get('content', ''))
        else:
            self.add('bot', 'هلا! اسألني عن أي موضوع بعد تهيئة الذكاء الاصطناعي المحلي؛ '
                            'عدد الرسائل غير محدود. أقدر أساعدك بالمذاكرة والتنظيم أيضًا.\n'
                            'اكتب سؤالك هنا، أو أمرًا مثل «مؤقت 25».')

    def _clear_placeholder(self, _event=None):
        if self.entry.get() == 'اكتب رسالتك أو أمرك هنا...':
            self.entry.delete(0, 'end')
            self.entry.config(fg=TXT)

    # ------------------------------------------------------------
    def add(self, tag, text):
        try:
            self.log.config(state='normal')
            self.log.insert('end', text + '\n', tag)
            self.log.see('end')
            self.log.config(state='disabled')
        except Exception:
            pass

    def set_status(self, text, color=None):
        try:
            self.status_lbl.config(text=text, fg=color or MUTED)
        except Exception:
            pass

    def update_header(self):
        try:
            ok = self.pet.ai_available()
            if ok:
                self.ai_lbl.config(text=ai.provider_label(self.pet.S) + ' جاهز',
                                   fg=GREEN_L, bg=BG3)
            else:
                self.ai_lbl.config(text='محلي (غير مهيأ)', fg=MUTED, bg=BG3)
        except Exception:
            pass

    def add_help(self):
        self.add('sys', 'دليل الاستخدام السريع')
        self.add('bot', 'المحادثة: اسألني عن أي موضوع\n'
                        'المذاكرة: مؤقت 25 • استراحة 5 • وقف المؤقت • كم باقي؟\n'
                        'التنظيم: خطط لي • حلّل جلستي • إحصائيات الأسبوع\n'
                        'الذكاء المحلي: اسألني عن أي موضوع (يعمل بدون إنترنت بعد التهيئة)\n'
                        'المراقبة: فعّل الوضع الصارم • وش فاتح الحين؟\n'
                        'التطبيقات: افتح كروم • اغلق كروم • سيب كروم شغال • احظر كروم\n'
                        'قائمة استثناء الوضع الصارم محفوظة في الإعدادات.\n'
                        'الصوت: ارفع الصوت • كتم • الأغنية التالية\n'
                        'الراحة: نوم بالمدة المحفوظة • نام 20 • اختيار مدة النوم • إيقاظ\n'
                        'تغيير المدة الافتراضية: الإعدادات ← المذاكرة\n'
                        'النظام: لقطة شاشة • اظهر سطح المكتب • اقفل الجهاز')

    def _quick(self, cmd):
        if cmd == '__settings__':
            self.pet.open_settings()
        elif cmd == '__clear__':
            self.clear()
        else:
            self.run(cmd)

    def submit(self):
        t = self.entry.get().strip()
        if not t or t == 'اكتب رسالتك أو أمرك هنا...':
            self.entry.delete(0, 'end')
            self.entry.config(fg=TXT)
            return
        self.entry.delete(0, 'end')
        self.entry.config(fg=TXT)
        self.run(t)

    def run(self, text):
        self.add('me', text)
        self.pet.handle(text)

    def clear(self):
        try:
            self.log.config(state='normal')
            self.log.delete('1.0', 'end')
            self.log.config(state='disabled')
        except Exception:
            pass
        self.pet.ai_history.clear()

    def show(self):
        p = self.pet
        p.bubble.hide()
        self.win.update_idletasks()
        w, h = 540, 650
        area = winapi.monitor_work_area(int(p.x), int(p.y), default=(0, 0, p.sw, p.sh))
        x = int(p.x + p.PW + 12)
        if x + w > area[2]:
            x = int(p.x - w - 12)
        x = max(area[0] + 6, min(x, area[2] - w - 6))
        y = max(area[1] + 6, min(int(p.y + p.PH - h), area[3] - h - 6))
        self.win.geometry('%dx%d+%d+%d' % (w, h, x, y))
        self.win.deiconify()
        self.win.lift()
        self.shown = True
        self.update_header()
        self.win.after(80, self.entry.focus_force)

    def hide(self):
        self.shown = False
        self.win.withdraw()

    def toggle(self):
        self.hide() if self.shown else self.show()


# ======================================================================= الفخم الصغير
class Pet:
    def __init__(self):
        self.root = tk.Tk()
        self.root.report_callback_exception = (
            lambda *a: core.log_error(''.join(traceback.format_exception(*a))))
        self.root.title(NAME)
        self.root.overrideredirect(True)
        self.root.attributes('-topmost', True)
        self.root.config(bg=KEY)
        try:
            self.root.attributes('-transparentcolor', KEY)
        except tk.TclError:
            pass

        self.sw, self.sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.S = brain.load_settings(core.DATA_DIR)
        self._norm_settings()
        self.q = queue.Queue()
        self.ai_history = ai.History(core.HISTORY_PATH)

        self.dpi = winapi.dpi_scale()
        self.scale = max(0.5, self.dpi * float(self.S.get('pet_scale', 1.0) or 1.0))
        self.expression = 'smile'
        self.expression_until = 0.0
        self.pose = 'body'
        self.pose_until = 0.0
        self.carried = False
        self.sleep_until = 0.0
        self.focus_alert_until = 0.0
        self._sleep_job = None
        self.blink_until = 0.0
        self.next_blink = time.time() + random.uniform(2.5, 5.5)
        self.vx = 0.0
        self.anim_cache = {}
        self.load_sprites()
        self.current_sprite = 'body'
        self.current_sprite_height = self.idle_h

        self.canvas = tk.Canvas(self.root, width=self.PW, height=self.PH, bg=KEY,
                                highlightthickness=0, bd=0)
        self.canvas.pack()
        self.img_item = self.canvas.create_image(self.PW // 2, self.PH - 4,
                                                 image=self.idle, anchor='s')
        self._make_pill()
        self.sleep_items = [self.canvas.create_text(0, 0, text='Z',
                                                     fill=GREEN_L, font=(FONT, 10, 'bold'),
                                                     state='hidden') for _ in range(3)]

        # الحالة
        area = winapi.monitor_work_area(default=(0, 0, self.sw, self.sh))
        saved = self.S.get('pet_position')
        if isinstance(saved, (list, tuple)) and len(saved) == 2:
            try:
                self.x = float(saved[0])
                self.y = float(area[3] - self.PH)
            except Exception:
                self.x = float(area[2] - self.PW - 60)
                self.y = float(area[3] - self.PH)
        else:
            self.x = float(area[2] - self.PW - 60)
            self.y = float(area[3] - self.PH)
        self._clamp_to_screen()

        self.state, self.dir, self.frame, self.tick_n = 'idle', -1, 0, 0
        self.state_until = time.time() + 4
        self.walk_phase = 0.0
        self._last_tick = time.time()
        self.turn_until = 0.0
        self.dragging = self.moved = False
        self.press = (0, 0)
        self.drag_off = (0, 0)
        self.vy = 0.0

        self.mode, self.mode_end, self.mode_total = None, 0.0, 0
        self.mode_start = 0.0
        self.sessions_done = 0
        self.nag_on = bool(self.S.get('nag_enabled', True))
        self.nag_off_date = None
        self.snooze_until = 0.0
        self.last_nag = {}
        self.nag_count = 0
        self.session_distractions = []
        self._closing_pids = set()
        self.reminders = []
        self.hidden_until = 0.0
        self._fs_hidden = False
        self._closing = False
        self._ai_hint_shown = False

        self.bubble = Bubble(self)
        self.panel = Panel(self)
        self.planner_window = None
        self.timer_overlay = TimerOverlay(self)
        self.settings = None

        c = self.canvas
        c.bind('<Button-1>', self.on_press)
        c.bind('<B1-Motion>', self.on_motion)
        c.bind('<ButtonRelease-1>', self.on_release)
        c.bind('<Button-3>', self.on_menu)

        self.nag_var = tk.BooleanVar(value=self.nag_on)
        self._build_menu()

        self.root.after(1000, self._welcome)
        self._tick_job = self.root.after(TICK_MS, self.tick)

    # -------------------------------------------------------------- إعدادات
    def _norm_settings(self):
        for k in ('distract_exes', 'browsers', 'allowed_exes', 'distract_words',
                  'fullscreen_game_exes'):
            self.S[k] = [str(x).strip().lower() for x in self.S.get(k, []) if str(x).strip()]

    def reload_settings(self, S=None):
        self.S = S if S is not None else brain.load_settings(core.DATA_DIR)
        self._norm_settings()
        self.nag_on = bool(self.S.get('nag_enabled', True))
        try:
            self.nag_var.set(self.nag_on)
        except Exception:
            pass
        try:
            self.root.attributes('-topmost', bool(self.S.get('always_on_top', True)))
        except Exception:
            pass
        want = max(0.5, self.dpi * float(self.S.get('pet_scale', 1.0) or 1.0))
        if abs(want - self.scale) > 0.02:
            self.scale = want
            self.rebuild()
        try:
            self.panel.update_header()
        except Exception:
            pass

    def save_settings(self):
        try:
            brain.save_settings(core.DATA_DIR, self.S)
        except Exception:
            core.log_error(traceback.format_exc())

    def _build_menu(self):
        m = self.menu = tk.Menu(self.root, tearoff=0, bg=BG2, fg=TXT,
                                activebackground=GREEN_D, activeforeground='white',
                                bd=0, font=(FONT, 10))
        m.add_command(label='لوحة الأوامر', command=self.panel.show)
        m.add_command(label='المهام والتقويم والمكافآت', command=self.open_planner)
        m.add_command(label='الإعدادات', command=self.open_settings)
        m.add_separator()
        m.add_command(label='ابدأ مؤقت مذاكرة', command=lambda: self.handle('مؤقت'))
        m.add_command(label='استراحة قصيرة', command=lambda: self.handle('استراحة'))
        m.add_command(label='أوقف المؤقت', command=lambda: self.handle('وقف المؤقت'))
        m.add_command(label='كم ذاكرت؟', command=lambda: self.handle('كم ذاكرت'))
        m.add_separator()
        m.add_checkbutton(label='تنبيه الإلهاء (روح ذاكر)', variable=self.nag_var,
                          command=self.toggle_nag)
        m.add_command(label='إخفاء 10 دقائق', command=lambda: self.hide_for(10))
        m.add_command(label='نوم بالمدة المحفوظة', command=self.sleep_for)
        m.add_command(label='اختيار مدة النوم...', command=self.choose_sleep_duration)
        m.add_command(label='إيقاظ', command=self.wake_up)
        m.add_command(label='إعادة ضبط الموضع', command=self.reset_position)
        m.add_separator()
        m.add_command(label='خروج', command=self.ask_quit)

    def toggle_nag(self):
        self.nag_on = bool(self.nag_var.get())
        self.S['nag_enabled'] = self.nag_on
        self.save_settings()

    def open_settings(self):
        self.bubble.hide()
        self.panel.hide()
        # نعيد بناء النافذة كل مرة حتى تعكس أي تغيير حصل بالأوامر
        if self.settings is not None:
            try:
                self.settings.hide()
                self.settings.win.destroy()
            except Exception:
                pass
            self.settings = None
        from settings_window import SettingsWindow
        self.settings = SettingsWindow(self)
        self.settings.show()

    def open_planner(self):
        self.bubble.hide()
        self.panel.hide()
        if self.planner_window is not None:
            try:
                self.planner_window.show()
                return
            except Exception:
                self.planner_window = None
        from planner_window import PlannerWindow
        self.planner_window = PlannerWindow(self)
        self.planner_window.show()

    # -------------------------------------------------------------- صور
    def _clean_alpha(self, im):
        """يجعل الخلفية الشفافة بلون مفتاح النافذة بدل الرمادي الباهت.

        نوافذ Tk الشفافة تعتمد على لون مفتاح واحد، لذا نركّب الصورة عليه
        مسبقًا حتى لا تظهر مستطيلات رمادية حول الشخصية.
        """
        im = im.convert('RGBA')
        bg = Image.new('RGBA', im.size, KEY_RGB + (255,))
        bg.paste(im, (0, 0), im)
        return bg

    def _img(self, name, h):
        im = self._clean_alpha(Image.open(os.path.join(core.ASSETS, name + '.png')))
        H = max(1, int(h * self.scale))
        return im.resize((max(1, int(im.width * H / im.height)), H), RES)

    def _tk(self, im):
        return ImageTk.PhotoImage(im.convert('RGBA'), master=self.root)

    def load_sprites(self):
        body_src = self._clean_alpha(Image.open(os.path.join(core.ASSETS, 'sheet_a01.png')))
        target_h = max(1, int(190 * self.scale))
        unit = target_h / body_src.height
        self.sprite_images = {}

        def add_scaled(name, im, height=None):
            height = im.height * unit if height is None else height
            width = max(1, int(im.width * height / im.height))
            self.sprite_images[name] = im.resize((width, max(1, int(height))), RES)

        add_scaled('body', body_src, target_h)
        for i in range(core.WALK_COUNT):
            im = self._clean_alpha(Image.open(os.path.join(
                core.ASSETS, 'walk%d.png' % i)))
            # The imported cycle has one shared canvas and a stable foot line.
            add_scaled('walk%d' % i, im, target_h)
        for i in range(1, 29):
            name = 'sheet_a%02d' % i
            im = self._clean_alpha(Image.open(os.path.join(
                core.ASSETS, name + '.png')))
            add_scaled(name, im)
        for i in range(core.WALK_COUNT):
            self.sprite_images['walkL%d' % i] = ImageOps.mirror(self.sprite_images['walk%d' % i])
        self.sprites = {name: self._tk(im) for name, im in self.sprite_images.items()}
        self.idle_h = self.sprite_images['body'].height
        self.idle = self.sprites['body']
        self.walk_r = [self.sprites['walk%d' % i] for i in range(core.WALK_COUNT)]
        self.walk_l = [self._tk(ImageOps.mirror(self.sprite_images['walk%d' % i]))
                       for i in range(core.WALK_COUNT)]
        pill_w = int(86 * self.scale)
        self.PW = max([im.width for im in self.sprite_images.values()] + [pill_w]) + int(28 * self.scale)
        tallest = max(im.height for im in self.sprite_images.values())
        self.PH = max(self.idle_h, tallest) + int(30 * self.scale)
        self.anim_cache = {}
        self.avatars = {f: self._avatar(f) for f in FACES}

    def _anim_frame(self, sprite_name, phase, moving):
        src = self.sprite_images.get(sprite_name, self.sprite_images['body'])
        if sprite_name == 'sheet_a08':
            key = (sprite_name, 'static')
            if key not in self.anim_cache:
                self.anim_cache[key] = self._tk(src)
            return self.anim_cache[key]
        if moving and sprite_name.startswith('walk'):
            # The GIF frames already contain the complete walk motion; keep them
            # untouched so the feet stay aligned and the limbs do not wobble twice.
            key = (sprite_name, 'cycle')
            if key not in self.anim_cache:
                self.anim_cache[key] = self._tk(src)
            return self.anim_cache[key]
        if moving:
            substep = int((phase % 1.0) * 12) % 12
            key = (sprite_name, 'move', substep)
            cached = self.anim_cache.get(key)
            if cached is not None:
                return cached
            wave = math.sin(substep / 12.0 * math.pi * 2.0)
            rise = 0.5 - 0.5 * math.cos(substep / 12.0 * math.pi * 4.0)
            direction = -1.0 if sprite_name.startswith(('walkL', 'runL')) else 1.0
            sx = 1.0 + 0.010 * rise
            sy = 1.0 - 0.018 * rise
            angle = direction * (1.1 + 0.9 * wave)
            size = (max(1, int(src.width * sx)), max(1, int(src.height * sy)))
            im = src.resize(size, RES)
            im = im.rotate(angle, Image.Resampling.BICUBIC, expand=True,
                           center=(im.width / 2, im.height), fillcolor=(0, 0, 0, 0))
            frame = self._tk(im)
            self.anim_cache[key] = frame
            return frame
        steps = 24
        step = int((phase % 1.0) * steps) % steps
        key = (sprite_name, 'idle', step)
        cached = self.anim_cache.get(key)
        if cached is not None:
            return cached
        wave = math.sin(step / steps * math.pi * 2)
        sx = 1.0 + wave * 0.006
        sy = 1.0 - wave * 0.012
        angle = wave * 0.35
        size = (max(1, int(src.width * sx)), max(1, int(src.height * sy)))
        im = src.resize(size, RES)
        if abs(angle) > 0.03:
            im = im.rotate(angle, Image.Resampling.BICUBIC, expand=True,
                           fillcolor=(0, 0, 0, 0))
        frame = self._tk(im)
        self.anim_cache[key] = frame
        return frame

    def _avatar(self, face, size_px=60):
        path = os.path.join(core.ASSETS, 'face_%s.png' % face)
        if not os.path.exists(path):
            path = os.path.join(core.ASSETS, 'face_smile.png')
        im = Image.open(path).convert('RGBA')
        side = min(im.width, int(im.height * 0.94))
        left = max(0, (im.width - side) // 2)
        size = max(8, int(size_px * self.scale))
        im = im.crop((left, 0, left + side, side)).resize(
            (max(1, size - int(size * 0.12)), max(1, size - int(size * 0.12))), RES)
        base = Image.new('RGBA', (size, size), BG)
        off = (size - im.width) // 2
        base.paste(im, (off, off), im)
        mask = Image.new('L', (size, size), 0)
        ImageDraw.Draw(mask).ellipse((2, 2, size - 2, size - 2), fill=255)
        out = Image.new('RGBA', (size, size), BG)
        out.paste(base, (0, 0), mask)
        ImageDraw.Draw(out).ellipse((1, 1, size - 2, size - 2), outline=GREEN, width=3)
        return ImageTk.PhotoImage(out.convert('RGB'), master=self.root)

    def _make_pill(self):
        pw, ph = int(86 * self.scale), int(22 * self.scale)
        x0 = (self.PW - pw) // 2
        self.pill_bg = self.canvas.create_rectangle(x0, 3, x0 + pw, 3 + ph, fill=BG,
                                                    outline=GREEN, width=2, state='hidden')
        self.pill_txt = self.canvas.create_text(self.PW // 2, 3 + ph // 2, text='',
                                                fill=GREEN_L, font=(FONT, 9, 'bold'),
                                                state='hidden')

    def rebuild(self):
        old_x, old_y = self.x, self.y
        self.load_sprites()
        self.canvas.config(width=self.PW, height=self.PH)
        self.canvas.coords(self.img_item, self.PW // 2, self.PH - 4)
        self.canvas.itemconfig(self.img_item, image=self.idle)
        self.canvas.delete(self.pill_bg)
        self.canvas.delete(self.pill_txt)
        self._make_pill()
        self.x, self.y = old_x, old_y
        self._clamp_to_screen()
        try:
            self.panel.avatar_lbl.config(image=self.avatars['smile'])
        except Exception:
            pass

    # -------------------------------------------------------------- شاشة
    def _area(self):
        return winapi.monitor_work_area(int(self.x + self.PW / 2),
                                        int(self.y + self.PH / 2),
                                        default=(0, 0, self.sw, self.sh))

    def _clamp_to_screen(self):
        a = self._area()
        self.x = max(a[0], min(self.x, a[2] - self.PW))
        ground = a[3] - self.PH
        if self.y > ground + 2 or self.y < a[1] - 200:
            self.y = ground
        self.y = max(a[1], min(self.y, ground))

    def reset_position(self):
        a = winapi.monitor_work_area(default=(0, 0, self.sw, self.sh))
        self.x = float(a[0] + (a[2] - a[0] - self.PW) / 2)
        self.y = float(a[3] - self.PH)
        self.vx = 0
        self.vy = 0
        self._save_position()

    def _save_position(self):
        try:
            self.S['pet_position'] = [int(self.x), int(self.y)]
            self.save_settings()
        except Exception:
            pass

    # -------------------------------------------------------------- فأرة
    def on_press(self, e):
        self.press = (e.x_root, e.y_root)
        self.drag_off = (e.x_root - self.x, e.y_root - self.y)
        self.moved = False
        self.carried = False

    def on_motion(self, e):
        if abs(e.x_root - self.press[0]) + abs(e.y_root - self.press[1]) > 5:
            self.moved = self.dragging = True
            self.carried = True
        if self.dragging:
            self.x = e.x_root - self.drag_off[0]
            self.y = e.y_root - self.drag_off[1]
            self._clamp_to_screen()

    def on_release(self, e):
        if not self.moved:
            self.panel.toggle()
        else:
            self.carried = False
            a = self._area()
            self.y = float(a[3] - self.PH)
            self.vy = 0
            self._save_position()
            new_dpi = winapi.dpi_scale(int(self.x), int(self.y))
            if abs(new_dpi - self.dpi) > 0.15:
                self.dpi = new_dpi
                self.scale = max(0.5, new_dpi * float(self.S.get('pet_scale', 1.0) or 1.0))
                self.rebuild()
        self.dragging = False
        self.vy = 0

    def on_menu(self, e):
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            try:
                self.menu.grab_release()
            except Exception:
                pass

    # -------------------------------------------------------------- كلام
    def say(self, text, face='smile', choices=None, timeout=6):
        self.expression = face if face in FACES else 'smile'
        self.expression_until = time.time() + max(3.0, min(9.0, len(text) / 12.0))
        self.pose = POSE_BY_FACE.get(self.expression, 'body')
        self.pose_until = self.expression_until
        try:
            self.bubble.show(text, face, choices, timeout)
        except Exception:
            core.log_error(traceback.format_exc())

    def reply(self, msg, face='smile'):
        if self.panel.shown:
            self.panel.add('bot', msg)
        else:
            self.say(msg, face, timeout=max(5, min(16, len(msg) / 7)))

    def confirm(self, msg, action, face='think'):
        if self.panel.shown:
            self.panel.add('bot', msg)
        self.say(msg, face, [('نعم', action),
                             ('لا', lambda: self.reply('تمام، لغيتها.', 'smile'))],
                 timeout=None)

    def bg(self, fn, *args):
        def run():
            try:
                res = fn(*args)
            except Exception:
                core.log_error(traceback.format_exc())
                res = ('صار خطأ بسيط، شوف ملف error.log', 'tired')
            if res:
                self.q.put(lambda r=res: self.reply(*r))
        threading.Thread(target=run, daemon=True).start()

    def drain(self):
        try:
            while True:
                self.q.get_nowait()()
        except queue.Empty:
            pass
        except Exception:
            core.log_error(traceback.format_exc())

    def _welcome(self):
        if self.S.get('first_run'):
            self.S['first_run'] = False
            self.save_settings()
            self.say('هلا! أنا الفخم الصغير، رفيقك للمذاكرة.\n'
                     'اضغط عليّ تفتح لوحة الأوامر، وكلك يمين للإعدادات.',
                     'smile', timeout=9)
        else:
            self.say('هلا، جاهز نذاكر؟', 'smile', timeout=5)

    def hide_for(self, minutes=10):
        self.bubble.hide()
        self.panel.hide()
        self.hidden_until = time.time() + minutes * 60
        self.timer_overlay.hide()
        self.root.withdraw()

    def _show_again(self):
        self.hidden_until = 0
        try:
            self.root.deiconify()
            self.root.lift()
        except Exception:
            pass
        self.update_timer()
        self.say('رجعت! وش نذاكر؟', 'wink', timeout=5)

    def sleep_for(self, minutes=None):
        if self.mode in ('focus', 'break'):
            self.say('ببقى صاحي وأمشي لين يخلص المؤقت.', 'serious', timeout=4)
            return
        if minutes is None:
            minutes = self.S.get('pet_sleep_minutes', 10)
        minutes = max(1, min(240, int(minutes)))
        if self._sleep_job:
            try:
                self.root.after_cancel(self._sleep_job)
            except Exception:
                pass
        self.sleep_until = time.time() + minutes * 60
        self.state = 'idle'
        self.vx = 0
        self.pose = 'sheet_a08'
        self.pose_until = self.sleep_until
        self.expression_until = self.sleep_until
        self.say('أرقد %d دقايق... لا تنسى ترجع.' % minutes, 'sleepy', timeout=4)
        self._sleep_job = self.root.after(minutes * 60 * 1000, self.wake_up)

    def choose_sleep_duration(self):
        minutes = simpledialog.askinteger(
            'نوم الشخصية', 'كم دقيقة تريد أن أنام؟', parent=self.root,
            minvalue=1, maxvalue=240,
            initialvalue=int(self.S.get('pet_sleep_minutes', 10)))
        if minutes is not None:
            self.sleep_for(minutes)

    def wake_up(self):
        if self._sleep_job:
            try:
                self.root.after_cancel(self._sleep_job)
            except Exception:
                pass
            self._sleep_job = None
        if not self.sleep_until:
            return
        self.sleep_until = 0
        self.pose_until = 0
        self.expression_until = 0
        self.say('رجعت! يلا نكمل.', 'surprised', timeout=4)

    # -------------------------------------------------------------- المؤقت
    def start_focus(self, minutes):
        if self.sleep_until:
            self.wake_up()
        self.mode, self.mode_total = 'focus', int(minutes) * 60
        self.mode_start = time.time()
        self.mode_end = self.mode_start + self.mode_total
        self.snooze_until = 0
        self.session_distractions = []
        self.pose_until = 0.0
        self.expression_until = 0.0
        self.focus_alert_until = 0.0
        self.state = 'walk'
        self.state_until = self.mode_start + 0.5
        self.vx = 0.0
        self.vy = 0.0
        self.walk_phase = 0.0
        self.update_timer()

    def start_break(self, minutes=None, long=False):
        if self.sleep_until:
            self.wake_up()
        if minutes:
            m = int(minutes)
        elif long:
            m = int(self.S.get('long_break_minutes', 15))
        else:
            m = int(self.S.get('break_minutes', 5))
        self.mode, self.mode_total = 'break', m * 60
        self.mode_start = time.time()
        self.mode_end = self.mode_start + self.mode_total
        self.state = 'walk'
        self.state_until = self.mode_start + 0.5
        self.pose_until = 0.0
        self.expression_until = 0.0
        self.update_timer()
        self.say('استرح %d دقايق، تستاهل.' % m, 'laugh', timeout=5)

    def elapsed_min(self):
        if not self.mode:
            return 0
        return int(max(0, time.time() - self.mode_start) // 60)

    def stop_timer(self):
        done = 0
        if self.mode == 'focus':
            done = self.elapsed_min()
            brain.add_minutes(core.DATA_DIR, done)
        self.mode = None
        self.update_timer()
        return done

    def timer_done(self):
        prev, total = self.mode, self.mode_total
        self.mode = None
        self.update_timer()
        if self.S.get('reminders_sound', True):
            winapi.beep()
        focus_min = int(self.S.get('pomodoro_minutes', 25))
        if prev == 'focus':
            brain.add_minutes(core.DATA_DIR, total // 60)
            self.sessions_done += 1
            focus_minutes = max(1, total // 60)
            awarded, progress = planner.award_study_session(
                core.DATA_DIR, uuid.uuid4().hex, focus_minutes)
            points = focus_minutes if awarded else 0
            if self.planner_window is not None:
                try:
                    self.planner_window.refresh_rewards()
                except Exception:
                    pass
            need = int(self.S.get('sessions_before_long_break', 4))
            long_due = need > 0 and self.sessions_done % need == 0
            choices = [('استراحة', lambda: self.start_break(long=long_due)),
                       ('جولة ثانية', lambda: self.start_focus(focus_min)),
                       ('خلاص', None)]
            self.say('خلص الوقت! برافو عليك، حصلت %d نقطة ومجموعك %d.' %
                     (points, progress['xp']), 'laugh', choices, timeout=None)
        elif prev == 'break':
            self.say('خلصت الاستراحة، يلا نرجع نذاكر', 'serious',
                     [('ابدأ جولة', lambda: self.start_focus(focus_min)),
                      ('5 دقايق بعد', lambda: self.start_break(5))], timeout=None)

    def update_timer(self):
        c = self.canvas
        c.itemconfig(self.pill_bg, state='hidden')
        c.itemconfig(self.pill_txt, state='hidden')
        if self.mode:
            rem = self.mode_end - time.time()
            if rem <= 0:
                self.timer_done()
                return
            self.timer_overlay.update(self.mode, rem)
        elif self.reminders:
            when, text = min(self.reminders, key=lambda item: item[0])
            self.timer_overlay.update('reminder', when - time.time(), text)
        else:
            self.timer_overlay.update()

    # -------------------------------------------------------------- تنبيه "روح ذاكر"
    def _quiet(self):
        return brain.in_quiet_hours(self.S)

    def _stationary(self, now):
        return self.mode is None and now < self.sleep_until

    def _turn_around(self, now):
        """وقفة قصيرة عند حافة الشاشة ثم يعكس الاتجاه بهدوء."""
        self.vx = 0.0
        self.dir *= -1
        self.state = 'idle'
        self.state_until = now + random.uniform(0.55, 0.95)
        self.turn_until = now + 0.30

    def check_foreground(self):
        now = time.time()
        if not self.nag_on or not self.S.get('monitor_enabled', True):
            return
        if self.mode == 'break' or now < self.snooze_until or now < self.sleep_until:
            return
        if self.nag_off_date == brain.today() or self._quiet():
            return
        strict_focus = self.mode == 'focus' and bool(self.S.get('strict_mode'))
        if self.bubble.shown and self.bubble.sticky and not strict_focus:
            return
        if self.panel.shown or (self.settings is not None and self.settings.shown) \
                or (self._fs_hidden and not strict_focus) or self.dragging:
            return
        fg = winapi.get_foreground()
        if not fg or fg['pid'] == os.getpid():
            return
        if not brain.is_distraction(self.S, fg):
            return
        strict = strict_focus
        cooldown = 10 if strict else int(self.S.get('nag_cooldown_seconds', 10))
        k = fg['exe'] + '|' + (fg['title'][:40] if fg['exe'] in self.S['browsers'] else '')
        last = self.last_nag.get(k, 0)
        if strict:
            # Close this foreground process even while the warning bubble is
            # on cooldown; avoid duplicate close jobs for one PID.
            self._terminate_distractor(fg)
            if now - last < cooldown:
                return
        elif now - last < cooldown:
            return
        self.last_nag[k] = now
        self.nag_count += 1
        self.nag(fg['hwnd'], fg, strict)

    def _terminate_distractor(self, fg):
        try:
            pid = int(fg.get('pid') or 0)
        except (TypeError, ValueError):
            return
        if not pid or pid in self._closing_pids:
            return
        self._closing_pids.add(pid)
        exe = str(fg.get('exe') or 'التطبيق')
        title = str(fg.get('title') or exe)[:70]
        hwnd = fg.get('hwnd')

        def close_process():
            if exe.lower() in self.S.get('browsers', []):
                ok, detail = winapi.close_window(hwnd)
            else:
                ok, detail = winapi.terminate_process(pid)
            self.q.put(lambda: self._close_distractor_done(
                pid, exe, title, ok, detail))

        threading.Thread(target=close_process, daemon=True).start()

    def _close_distractor_done(self, pid, exe, title, ok, detail):
        self._closing_pids.discard(pid)
        if not ok:
            core.log_error('تعذر إغلاق %s (PID %s): %s' % (exe, pid, detail))
            if self.mode == 'focus' and not self._closing:
                self.say('ما قدرت أغلق نافذة «%s». تحقق من أنها قابلة للإغلاق.' % title,
                         'serious', timeout=5)

    def nag(self, hwnd=None, fg=None, strict=False):
        if self.mode == 'focus':
            subject = ((fg or {}).get('title') or (fg or {}).get('exe') or 'هذا التطبيق')[:60]
            self.session_distractions.append((time.time(), subject))
            if strict:
                text = random.choice(STRICT_NAGS) % subject
            else:
                text = random.choice((
                    'صحصح! اترك %s وارجع للمذاكرة.' % subject,
                    'انتبه لي! اقفل %s وكمل مؤقتك.' % subject,
                    'هذا وقت المذاكرة، خلّ %s بعدين.' % subject,
                ))
            self.say(text, 'angry', timeout=5)
            self.focus_alert_until = time.time() + 5
            self.expression_until = self.focus_alert_until
            self.pose_until = self.focus_alert_until
        elif strict:
            subject = ((fg or {}).get('title') or (fg or {}).get('exe') or 'هذا التطبيق')[:70]
            self.session_distractions.append((time.time(), subject))
            text = random.choice(STRICT_NAGS) % subject
            self.say(text, 'angry', [
                ('سكّرت المشتّت', lambda: self.nag_ok(hwnd)),
                ('خلصت مذاكرتي', self.nag_done),
            ], timeout=25)
        else:
            text = 'روح ذاكر' if self.nag_count <= 1 else random.choice(NAGS)
            face = 'serious' if self.nag_count % 3 == 1 else 'angry'
            self.say(text, face, [
                ('تمام، بذاكر الحين', lambda: self.nag_ok(hwnd)),
                ('بس خمس دقايق', lambda: self.nag_snooze(5)),
                ('خلصت مذاكرة اليوم', self.nag_done),
            ], timeout=45)
        if self.S.get('reminders_sound', True):
            winapi.beep()

    def nag_ok(self, hwnd):
        if hwnd:
            winapi.minimize(hwnd)
        if self.mode != 'focus':
            self.start_focus(int(self.S.get('pomodoro_minutes', 25)))
        self.say('فاهم', 'wink', timeout=4)

    def nag_snooze(self, m):
        self.snooze_until = time.time() + m * 60
        self.say('خمس دقايق بس... وأرجع لك', 'think', timeout=4)
        self.root.after(int(m * 60 * 1000), lambda: self.nag(None))

    def nag_done(self):
        goal = int(self.S.get('daily_goal_minutes', 90))
        done = brain.minutes_today(core.DATA_DIR) + self.elapsed_min()
        if done >= goal:
            self.nag_off_date = brain.today()
            self.say('برافو! ذاكرت %d دقيقة اليوم. ارتاح.' % done, 'laugh', timeout=6)
        else:
            self.say('ذاكرت %d دقيقة بس وهدفك %d. كمّل شوي!' % (done, goal), 'serious', [
                ('ابدأ مؤقت', lambda: (self.start_focus(int(self.S.get('pomodoro_minutes', 25))),
                                       self.say('فاهم', 'wink', timeout=3))),
                ('تعبت خلاص', self.give_up)], timeout=None)

    def give_up(self):
        self.nag_off_date = brain.today()
        self.say('طيب... بكرة نعوّض.', 'tired', timeout=5)

    # -------------------------------------------------------------- الأوامر
    def handle(self, text):
        text = (text or '').strip()
        if not text:
            return
        try:
            intent = brain.parse_command(text, self.S.get('custom_commands'))
        except Exception:
            core.log_error(traceback.format_exc())
            self.reply('صار خطأ بسيط، شوف ملف error.log', 'tired')
            return
        if intent.get('kind') == 'unknown':
            self._unknown(text)
            return
        try:
            self.run_intent(intent)
        except Exception:
            core.log_error(traceback.format_exc())
            self.reply('صار خطأ بسيط، شوف ملف error.log', 'tired')

    def coach_context(self):
        fg = winapi.get_foreground()
        remaining = max(0, int(self.mode_end - time.time())) if self.mode else 0
        return {
            'mode': self.mode,
            'remaining_min': math.ceil(remaining / 60),
            'today_min': brain.minutes_today(core.DATA_DIR) + self.elapsed_min(),
            'daily_goal': int(self.S.get('daily_goal_minutes', 90)),
            'active_title': (fg or {}).get('title', ''),
            'active_exe': (fg or {}).get('exe', ''),
            'is_distraction': bool(fg and brain.is_distraction(self.S, fg)),
            'distractions': len(self.session_distractions),
            'strict': bool(self.S.get('strict_mode')),
        }

    def _unknown(self, text):
        if self.ai_available():
            self.ai_chat(text)
            return
        reply = coach.respond(text, self.coach_context())
        if not self._ai_hint_shown:
            self._ai_hint_shown = True
            reply += ('\n\nللأسئلة العامة، فعّل الذكاء الاصطناعي المحلي من الإعدادات '
                      'ثم اضغط «تهيئة المحرك المحلي» مرة واحدة.')
        self.reply(reply, 'serious')

    def ai_available(self):
        try:
            return bool(self.S.get('ai_enabled')) and local_ai.ready(self.S)
        except Exception:
            return False

    def ai_chat(self, text):
        if not self.ai_available():
            self.reply('المحادثة الذكية غير مفعّلة أو المحرك المحلي غير مهيأ.\n'
                       'من الإعدادات ← الذكاء الاصطناعي اضغط «تهيئة المحرك المحلي».',
                       'think')
            return
        self.ai_history.add('user', text)
        stats = self.coach_context()
        msgs = self.ai_history.payload(self.S, stats)
        try:
            self.panel.set_status('يفكر محليًا…', AMBER)
        except Exception:
            pass

        def work():
            reply, err = ai.chat(self.S, msgs, context=stats)
            self.q.put(lambda: self._ai_done(reply, err))

        threading.Thread(target=work, daemon=True).start()

    def _ai_done(self, reply, err):
        try:
            self.panel.set_status('جاهز')
        except Exception:
            pass
        if err:
            # لا نحتفظ برسالة فاشلة في السجل
            if self.ai_history.messages and self.ai_history.messages[-1].get('role') == 'user':
                self.ai_history.messages.pop()
                self.ai_history.save()
            if self.panel.shown:
                self.panel.add('err', 'تعذر تشغيل المحرك المحلي: ' + err)
            else:
                self.say('تعذر تشغيل المحرك المحلي.\n' + err, 'tired', timeout=9)
            return
        self.ai_history.add('assistant', reply)
        if len(reply) > 220:
            self.panel.show()
            self.panel.add('bot', reply)
        else:
            self.reply(reply, 'smile')

    def run_intent(self, i):
        k = i['kind']
        if k == 'empty':
            return
        if k == 'help':
            self.panel.show()
            self.panel.add_help()
            return
        if k == 'greet':
            return self.reply(random.choice(['هلا والله! وش نذاكر اليوم؟',
                                             'هلا! جاهز للمذاكرة؟']), 'smile')
        if k == 'thanks':
            return self.reply(random.choice(['العفو!', 'أي وقت، أنا معك.']), 'wink')
        if k == 'identity':
            return self.reply('أنا الفخم الصغير، رفيقك على سطح المكتب. أساعدك تذاكر، '
                              'أفتح لك التطبيقات، وأتكلم معك.', 'smile')
        if k == 'settings':
            return self.open_settings()
        if k == 'strict_mode':
            self.S['strict_mode'] = bool(i['on'])
            self.save_settings()
            state = 'شغّال ويغلق التطبيقات المشتتة أثناء المذاكرة' if i['on'] else 'مطفي'
            return self.reply('الوضع الصارم صار ' + state + '.', 'serious' if i['on'] else 'wink')
        if k == 'allow_app':
            exe = brain.process_name(i['name'])
            if not exe or exe.lower() == '.exe':
                return self.reply('ما عرفت اسم عملية %s. اكتب اسمها بالإنجليزي مثل chrome.exe.' %
                                  i['name'], 'think')
            allowed = self.S.setdefault('allowed_exes', [])
            if exe.lower() not in allowed:
                allowed.append(exe.lower())
                self.save_settings()
            return self.reply('تمام، حفظت استثناء %s؛ سيبقى مفتوحًا في الوضع الصارم.' % i['name'],
                              'wink')
        if k == 'block_app':
            exe = brain.process_name(i['name'])
            if not exe or exe.lower() == '.exe':
                return self.reply('ما عرفت اسم عملية %s. اكتب اسمها بالإنجليزي مثل chrome.exe.' %
                                  i['name'], 'think')
            exe = exe.lower()
            allowed = self.S.setdefault('allowed_exes', [])
            if exe in allowed:
                allowed.remove(exe)
            distract = self.S.setdefault('distract_exes', [])
            if exe not in distract:
                distract.append(exe)
                self.save_settings()
            return self.reply('أضفت %s لقائمة المشتتات؛ سيغلقه الوضع الصارم أثناء المؤقت.' %
                              i['name'], 'serious')
        if k == 'active_window':
            fg = winapi.get_foreground()
            if not fg:
                return self.reply('ما قدرت أقرأ النافذة الحالية.', 'think')
            subject = fg.get('title') or fg.get('exe') or 'نافذة غير معروفة'
            return self.reply('الآن فاتح عندك: %s\nالعملية: %s' % (subject, fg.get('exe') or 'غير معروفة'),
                              'serious')
        if k == 'study_plan':
            return self.reply(coach.study_plan(self.coach_context()), 'think')
        if k == 'session_analysis':
            return self.reply(coach.session_analysis(self.coach_context()), 'serious')
        if k == 'pet_sleep':
            self.sleep_for(i.get('minutes'))
            return
        if k == 'timer_start':
            m = i.get('minutes') or int(self.S.get('pomodoro_minutes', 25))
            self.start_focus(m)
            extra = ''
            if i.get('focus_app'):
                self.bg(self.do_open, 'focus to-do')
                extra = ' وفتحت لك Focus To-Do.'
            return self.reply('بدأت مؤقت المذاكرة %d دقيقة. ركّز!%s' % (m, extra), 'wink')
        if k == 'timer_stop':
            if not self.mode:
                return self.reply('ما في مؤقت شغّال.', 'think')
            done = self.stop_timer()
            return self.reply('وقفت المؤقت. حسبت لك %d دقيقة مذاكرة.' % done, 'smile')
        if k == 'timer_remaining':
            if not self.mode:
                return self.reply('ما في مؤقت شغّال. اكتب "مؤقت 25" نبدأ.', 'think')
            rem = max(0, int(self.mode_end - time.time()))
            mm, ss = divmod(rem, 60)
            kind = 'مذاكرة' if self.mode == 'focus' else 'استراحة'
            return self.reply('باقي %d دقيقة و%d ثانية من %s.' % (mm, ss, kind), 'smile')
        if k == 'break_start':
            m = i.get('minutes')
            self.start_break(m)
            return
        if k == 'goal_set':
            self.S['daily_goal_minutes'] = i['minutes']
            self.save_settings()
            return self.reply('تمام، هدفك اليوم %d دقيقة.' % i['minutes'], 'wink')
        if k == 'stats':
            m = brain.minutes_today(core.DATA_DIR) + self.elapsed_min()
            goal = int(self.S.get('daily_goal_minutes', 90))
            streak = brain.streak_days(core.DATA_DIR)
            tail = ('ما شاء الله، وصلت الهدف!' if m >= goal
                    else 'باقي %d دقيقة للهدف.' % (goal - m))
            return self.reply('ذاكرت اليوم %d دقيقة من هدفك %d. %s\n'
                              'سلسلة المذاكرة: %d يوم.' % (m, goal, tail, streak),
                              'laugh' if m >= goal else 'serious')
        if k == 'stats_week':
            rows = brain.week_stats(core.DATA_DIR)
            names = ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد']
            lines = ['%s: %d د' % (names[d.weekday()], v) for d, v in rows]
            total = sum(v for _, v in rows)
            wgoal = int(self.S.get('weekly_goal_minutes', 450))
            best = max(rows, key=lambda r: r[1])
            return self.reply('هذا الأسبوع: %d دقيقة من هدف %d.\n%s\nأفضل يوم: %s (%d د)' % (
                total, wgoal, ' • '.join(lines),
                names[best[0].weekday()], best[1]), 'smile')
        if k == 'study_mode':
            self.nag_on = bool(i['on'])
            self.nag_var.set(self.nag_on)
            self.S['nag_enabled'] = self.nag_on
            self.save_settings()
            return self.reply('تمام، وضع المذاكرة ' +
                              ('شغّال. بنبهك إذا انشغلت.' if self.nag_on else 'مطفي.'),
                              'wink')
        if k == 'open':
            return self.bg(self.do_open, i['name'])
        if k == 'custom':
            winapi.run_target(i['target'])
            return self.reply('تمام، شغّلت %s' % i['name'], 'smile')
        if k == 'close':
            exe = brain.process_name(i['name'])
            if not exe:
                return self.reply('ما عرفت أي برنامج تقصد.', 'think')
            return self.confirm('أسكّر %s؟' % i['name'],
                                lambda: self.bg(self.do_close, exe, i['name']))
        if k == 'volume':
            steps = max(1, (i.get('n') or 10) // 2)
            winapi.volume(i['dir'], steps)
            return self.reply({'up': 'رفعت الصوت', 'down': 'نزّلت الصوت',
                               'mute': 'كتمت/رجّعت الصوت'}[i['dir']], 'smile')
        if k == 'media':
            winapi.media(i['what'])
            return self.reply('تم.', 'smile')
        if k == 'screenshot':
            self._screenshot()
            return
        if k == 'lock':
            self.reply('قفلت الجهاز.', 'smile')
            return winapi.lock()
        if k in ('shutdown', 'restart', 'sleep'):
            name = {'shutdown': 'أطفي الجهاز (بعد 30 ثانية، وتقدر تقول "الغ الإطفاء")',
                    'restart': 'أعيد تشغيل الجهاز (بعد 30 ثانية)',
                    'sleep': 'أنيّم الجهاز'}[k]
            return self.confirm(name + '؟', lambda: self._power(k))
        if k == 'cancel_shutdown':
            winapi.power('cancel')
            return self.reply('لغيت الإطفاء.', 'laugh')
        if k == 'show_desktop':
            winapi.show_desktop()
            return
        if k == 'search':
            webbrowser.open('https://www.google.com/search?q=' + quote(i['q']))
            return self.reply('بحثت لك عن: ' + i['q'], 'smile')
        if k == 'time':
            return self.reply(datetime.datetime.now().strftime('الساعة الحين %I:%M %p'), 'smile')
        if k == 'date':
            now = datetime.datetime.now()
            return self.reply(now.strftime('اليوم %A، %d/%m/%Y'), 'smile')
        if k == 'remind':
            self._set_reminder(i['minutes'], i.get('text') or 'التذكير')
            return
        if k == 'hide':
            self.hide_for(10)
            return
        if k == 'quit':
            return self.ask_quit()
        return self.reply('ما فهمت عليك. اكتب "مساعدة" تشوف وش أقدر أسوي.', 'think')

    def _power(self, action):
        winapi.power(action)
        self.reply('تمام.', 'smile')

    def _screenshot(self):
        def work():
            try:
                path = winapi.screenshot()
                self.q.put(lambda: self.say('صوّرت الشاشة وحفظتها هنا:\n' + path, 'wink',
                                            [('افتح المجلد',
                                              lambda: winapi.startfile(os.path.dirname(path)))],
                                            timeout=12))
            except Exception:
                core.log_error(traceback.format_exc())
                self.q.put(lambda: self.reply('ما قدرت آخذ لقطة الشاشة.', 'tired'))
        threading.Thread(target=work, daemon=True).start()

    def _set_reminder(self, minutes, text):
        when = time.time() + minutes * 60
        self.reminders.append((when, text))
        self.reply('تمام، بذكرك بعد %d دقيقة: %s' % (minutes, text), 'wink')
        self.update_timer()
        self.root.after(int(minutes * 60 * 1000), lambda: self._fire_reminder(when, text))

    def _fire_reminder(self, when, text=None):
        # Accept the old one-argument callback too, in case an already queued
        # reminder was created by an older in-memory callback.
        if text is None:
            text = when
            match = next((item for item in self.reminders if item[1] == text), None)
        else:
            match = (when, text)
        if match in self.reminders:
            self.reminders.remove(match)
        self.update_timer()
        if self.S.get('reminders_sound', True):
            winapi.beep()
        if self.hidden_until:
            self.hidden_until = 0
            try:
                self.root.deiconify()
            except Exception:
                pass
            self.update_timer()
        self.say('تذكير: ' + text, 'surprised', timeout=10)

    def do_open(self, name):
        k = brain.key(name)
        spec = brain.BUILTIN.get(k)
        if spec:
            winapi.launch(spec)
            return ('فتحت ' + name, 'smile')
        fp = brain.folder_path(k)
        if fp:
            winapi.startfile(fp)
            return ('فتحت مجلد ' + name, 'smile')
        url = brain.SITES.get(k) or brain.url_from(name)
        if url:
            webbrowser.open(url)
            return ('فتحت ' + name, 'smile')
        term = brain.APP_ALIASES.get(k, name)
        item = brain.match_start_menu(term, winapi.start_menu_items())
        if item:
            winapi.startfile(item)
            return ('فتحت ' + name, 'smile')
        app = brain.match_store(term, winapi.store_apps())
        if app:
            winapi.launch_store_app(app['AppID'])
            return ('فتحت ' + name, 'smile')
        exe = shutil.which(term)
        if exe:
            winapi.launch(exe)
            return ('فتحت ' + name, 'smile')
        return ('ما لقيت تطبيق اسمه "%s". جرّب اسمه بالإنجليزي، '
                'أو أضفه في custom_commands داخل settings.json.' % name, 'think')

    def do_close(self, exe, name):
        ok, out = winapi.taskkill(exe)
        if ok:
            return ('سكّرت ' + name, 'smile')
        return ('ما لقيت %s شغّال (أو ما قدرت أسكّره).' % name, 'think')

    def ask_quit(self):
        if messagebox.askyesno(NAME, 'تخرج من الفخم الصغير؟', parent=self.root):
            self.shutdown()

    def shutdown(self):
        if self._closing:
            return
        self._closing = True
        try:
            self.timer_overlay.hide()
        except Exception:
            pass
        try:
            if getattr(self, '_tick_job', None):
                self.root.after_cancel(self._tick_job)
                self._tick_job = None
        except Exception:
            pass
        try:
            if getattr(self, '_sleep_job', None):
                self.root.after_cancel(self._sleep_job)
                self._sleep_job = None
        except Exception:
            pass
        try:
            if self.mode == 'focus':
                brain.add_minutes(core.DATA_DIR, self.elapsed_min())
            self.mode = None
            self._save_position()
        except Exception:
            core.log_error(traceback.format_exc())
        try:
            local_ai.shutdown()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    # -------------------------------------------------------------- الحلقة الرئيسية
    def tick(self):
        try:
            self.drain()
            self.tick_n += 1
            now = time.time()
            dt = min(0.05, max(0.0, now - self._last_tick))
            self._last_tick = now

            if self.hidden_until and now >= self.hidden_until:
                self._show_again()
            if self.hidden_until:
                return

            area = self._area()
            ground = area[3] - self.PH

            active_timer = self.mode in ('focus', 'break')
            stationary = self._stationary(now) and not active_timer
            busy = (stationary or
                    (not active_timer and (self.bubble.shown or self.panel.shown or
                     (self.settings is not None and self.settings.shown))) or
                    self.dragging or self.y < ground)

            if stationary:
                self.state = 'idle'
                self.vx = 0.0
                self.vy = 0.0
            elif not self.dragging:
                if self.y < ground:
                    self.vy = min(self.vy + 1.2, 14)
                    self.y = min(ground, self.y + self.vy)
                elif self.y > ground:
                    self.y = float(ground)
                    self.vy = 0
                else:
                    self.vy = 0

                if busy:
                    self.state = 'idle'
                    self.vx *= 0.82
                elif active_timer:
                    self.state = 'walk'
                    self.state_until = now + 0.5
                elif now >= self.state_until and now >= self.turn_until:
                    if self.state == 'idle' and random.random() < 0.72:
                        self.state = 'walk'
                        self.dir = random.choice((-1, 1))
                        self.state_until = now + random.uniform(3.5, 8.0)
                        self.walk_phase = random.choice((0.0, 0.5))
                    else:
                        self.state = 'idle'
                        self.state_until = now + random.uniform(3.5, 9.0)

                speed = 104.0
                target_vx = (speed * self.scale * self.dir
                             if self.state == 'walk' and not busy else 0.0)
                rate = 5.0 if target_vx else 6.5
                self.vx += (target_vx - self.vx) * min(1.0, rate * dt)
                if abs(self.vx) < 2.0:
                    self.vx = 0.0
                if not stationary:
                    self.x += self.vx * dt
                    if self.x <= area[0]:
                        self.x = float(area[0])
                        self._turn_around(now)
                    elif self.x >= area[2] - self.PW:
                        self.x = float(area[2] - self.PW)
                        self._turn_around(now)

            if now > self.expression_until:
                self.expression = 'smile'
                self.pose = 'body'
            walking = (self.state == 'walk' and not self.dragging and
                       self.y >= ground and abs(self.vx) > 1.0)
            if walking:
                self.walk_phase = (self.walk_phase +
                                   dt / core.WALK_CYCLE_SECONDS) % 1.0
            else:
                self.walk_phase = 0.0
            idle_phase = (now * 0.35) % 1.0
            if now < self.sleep_until and not active_timer:
                sprite_name = 'sheet_a08'
                render_phase = idle_phase
            elif self.carried and self.dragging:
                sprite_name = 'sheet_a25'
                render_phase = idle_phase
            elif walking:
                index = int(self.walk_phase * core.WALK_COUNT) % core.WALK_COUNT
                sprite_name = ('walkL%d' if self.dir < 0 else 'walk%d') % index
                render_phase = self.walk_phase
            elif active_timer:
                sprite_name = 'body'
                render_phase = idle_phase
            elif now < self.pose_until and self.pose in self.sprite_images:
                sprite_name = self.pose
                render_phase = idle_phase
            elif self.mode == 'break':
                sprite_name = 'sheet_a22'
                render_phase = idle_phase
            elif self._quiet():
                sprite_name = 'sheet_a08'
                render_phase = idle_phase
            elif busy:
                sprite_name = 'body'
                render_phase = idle_phase
            else:
                sprite_name = 'body'
                render_phase = idle_phase
            img = self._anim_frame(sprite_name, render_phase, walking)
            self.current_sprite = sprite_name
            self.current_sprite_height = self.sprite_images[sprite_name].height
            if walking:
                bob = 0.0
            elif sprite_name in ('body', 'sheet_a22'):
                bob = math.sin(idle_phase * math.pi * 2) * 0.7 * self.scale
            else:
                bob = 0.0
            self.canvas.itemconfig(self.img_item, image=img)
            self.canvas.coords(self.img_item, self.PW // 2, self.PH - 4 + bob)
            sleeping = now < self.sleep_until and not active_timer and sprite_name != 'sheet_a08'
            for i, item in enumerate(self.sleep_items):
                if sleeping:
                    phase = (now * 0.35 + i / 3.0) % 1.0
                    zx = self.PW / 2 + 18 + i * 9 + math.sin(phase * math.pi * 2) * 3
                    zy = self.PH - 4 - self.current_sprite_height - 8 - phase * 28
                    self.canvas.coords(item, zx, zy)
                    self.canvas.itemconfig(item, state='normal')
                else:
                    self.canvas.itemconfig(item, state='hidden')
            self.root.geometry('%dx%d+%d+%d' % (self.PW, self.PH, int(self.x), int(self.y)))

            if self.tick_n % 10 == 0:
                self.update_timer()
                if self.tick_n % 30 == 0:
                    self._check_fullscreen()
                self.check_foreground()
            if self.tick_n % 120 == 0:
                self._check_dpi()
            if self.bubble.shown:
                self.bubble.place()
        except Exception:
            core.log_error(traceback.format_exc())
        finally:
            if not self._closing:
                self._tick_job = self.root.after(TICK_MS, self.tick)

    def _check_fullscreen(self):
        if not self.S.get('hide_on_fullscreen', True):
            if self._fs_hidden:
                self._fs_hidden = False
                self.root.deiconify()
                self.update_timer()
            return
        fg = winapi.get_foreground()
        fs = bool(fg and fg['pid'] != os.getpid()
                  and brain.is_fullscreen_game_process(self.S, fg)
                  and winapi.is_fullscreen(fg['hwnd']))
        if fs and not self._fs_hidden:
            self._fs_hidden = True
            self.bubble.hide()
            self.timer_overlay.hide()
            self.root.withdraw()
        elif not fs and self._fs_hidden:
            self._fs_hidden = False
            if not self.hidden_until:
                self.root.deiconify()
                self.update_timer()

    def _check_dpi(self):
        try:
            d = winapi.dpi_scale(int(self.x), int(self.y))
            if abs(d - self.dpi) > 0.15:
                self.dpi = d
                self.scale = max(0.5, d * float(self.S.get('pet_scale', 1.0) or 1.0))
                self.rebuild()
        except Exception:
            pass


def main():
    winapi.set_dpi_aware()
    if not winapi.single_instance():
        try:
            import tkinter.messagebox as mb
            r = tk.Tk()
            r.withdraw()
            mb.showinfo(NAME, 'الفخم الصغير شغال من قبل.')
            r.destroy()
        except Exception:
            pass
        return
    missing = core.ensure_assets()
    if missing:
        core.fatal('ناقص صور الشخصية:\n' + ', '.join(missing) +
                   '\n\nشغّل: python tools/extract_sprites.py')
    Pet().root.mainloop()


if __name__ == '__main__':
    try:
        main()
    except Exception:
        core.fatal('تعطّل %s:\n%s' % (NAME, traceback.format_exc()))
