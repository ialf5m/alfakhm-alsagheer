# -*- coding: utf-8 -*-
"""نافذة إعدادات الفخم الصغير."""
import os
import threading
import time

import tkinter as tk
from tkinter import messagebox, ttk, filedialog

import core
import brain
import winapi
import ai
import local_ai


class SettingsWindow:
    def __init__(self, pet):
        self.pet = pet
        self.S = pet.S
        self.shown = False
        self._test_poll = None
        self._ai_busy = False
        self._ai_cancel = None
        self._ai_last = 0.0
        self._ai_ok = None

        w = self.win = tk.Toplevel(pet.root)
        w.withdraw()
        w.title(core.APP_NAME + ' — الإعدادات')
        w.configure(bg=core.BG)
        w.minsize(780, 640)
        w.geometry('840x660')
        # تظهر الإعدادات فوق الشخصية دائمًا أثناء فتحها.
        try:
            w.attributes('-topmost', True)
        except Exception:
            pass
        try:
            w.iconbitmap(os.path.join(core.ASSETS, 'icon.ico'))
        except Exception:
            pass
        w.protocol('WM_DELETE_WINDOW', self.hide)

        # شريط تمرير داكن يطابق ألوان الواجهة بدل شريط ويندوز الأبيض.
        self._ttk = ttk.Style(w)
        try:
            self._ttk.theme_use('clam')
            self._ttk.configure('Dark.Vertical.TScrollbar', width=10,
                                background='#2b5c45', troughcolor=core.BG,
                                bordercolor=core.BG, arrowcolor=core.MUTED,
                                darkcolor='#2b5c45', lightcolor='#2b5c45',
                                relief='flat')
            self._ttk.map('Dark.Vertical.TScrollbar',
                          background=[('active', core.GREEN_D)])
            self._ttk.configure('Dark.TCombobox', fieldbackground=core.BG2,
                                background=core.BG3, foreground=core.TXT,
                                arrowcolor=core.GREEN_L, bordercolor=core.BORDER,
                                lightcolor=core.BORDER, darkcolor=core.BORDER)
            self._ttk.map('Dark.TCombobox',
                          fieldbackground=[('readonly', core.BG2)],
                          foreground=[('readonly', core.TXT)],
                          background=[('active', core.GREEN_D)])
            self._ttk.configure('Dark.TCheckbutton', background=core.BG,
                                foreground=core.TXT, font=(core.FONT, 11),
                                padding=(5, 5), focuscolor=core.BG,
                                indicatorcolor=core.BG3)
            self._ttk.map('Dark.TCheckbutton',
                          background=[('active', core.BG)],
                          foreground=[('active', core.GREEN_L)],
                          indicatorcolor=[('selected', core.GREEN),
                                          ('!selected', core.BG3)])
        except Exception:
            pass

        # رأس
        head = tk.Frame(w, bg=core.BG)
        head.pack(fill='x', padx=18, pady=(14, 4))
        tk.Label(head, text='الإعدادات', bg=core.BG, fg=core.GREEN_L,
                 font=(core.FONT, 18, 'bold')).pack(side='right')
        try:
            from PIL import Image, ImageTk
            brand = Image.open(os.path.join(core.ASSETS, 'alf5m-logo.png')).convert('RGBA')
            brand.thumbnail((76, 48), Image.Resampling.LANCZOS)
            self.header_logo = ImageTk.PhotoImage(brand)
            tk.Label(head, image=self.header_logo, bg=core.BG).pack(side='right', padx=10)
        except Exception:
            self.header_logo = None
        tk.Label(head, text=core.APP_NAME + '  v' + core.VERSION, bg=core.BG,
                 fg=core.MUTED, font=(core.FONT, 9)).pack(side='left')

        body = tk.Frame(w, bg=core.BG)
        body.pack(fill='both', expand=True, padx=14, pady=6)

        # شريط جانبي
        side = tk.Frame(body, bg=core.BG2, width=172)
        side.pack(side='right', fill='y', padx=(10, 0))
        side.pack_propagate(False)
        self.nav = {}
        for name, label in (('general', 'عام'), ('study', 'المذاكرة'),
                            ('monitor', 'المراقبة'), ('ai', 'الذكاء الاصطناعي'),
                            ('about', 'حول')):
            b = tk.Button(side, text=label, anchor='e', relief='flat', bd=0,
                          bg=core.BG2, fg=core.TXT, activebackground=core.GREEN_D,
                          activeforeground='white', font=(core.FONT, 11, 'bold'),
                          padx=12, pady=10, cursor='hand2',
                          command=lambda n=name: self.show_tab(n))
            b.pack(fill='x', padx=8, pady=3)
            self.nav[name] = b

        self.content = tk.Frame(body, bg=core.BG)
        self.content.pack(side='right', fill='both', expand=True)

        self.frames = {}
        self._canvases = {}
        self._active = 'general'
        self.frames['general'] = self._tab_general()
        self.frames['study'] = self._tab_study()
        self.frames['monitor'] = self._tab_monitor()
        self.frames['ai'] = self._tab_ai()
        self.frames['about'] = self._tab_about()

        # شريط سفلي
        foot = tk.Frame(w, bg=core.BG)
        foot.pack(fill='x', padx=18, pady=(4, 14))
        tk.Button(foot, text='حفظ وإغلاق', command=self.save, bg=core.GREEN,
                  fg='#05140b', relief='flat', bd=0, padx=18, pady=8,
                  font=(core.FONT, 12, 'bold'), cursor='hand2').pack(side='left')
        tk.Button(foot, text='إلغاء', command=self.hide, bg=core.BG2, fg=core.TXT,
                  relief='flat', bd=0, padx=16, pady=8,
                  font=(core.FONT, 11), cursor='hand2').pack(side='left', padx=8)
        self.status = tk.Label(foot, text='', bg=core.BG, fg=core.RED,
                               font=(core.FONT, 10), anchor='e', justify='right')
        self.status.pack(side='right', fill='x', expand=True)

        self.show_tab('general')

    # ------------------------------------------------------------ أدوات
    def _row(self, parent, label, hint=''):
        f = tk.Frame(parent, bg=core.BG)
        f.pack(fill='x', pady=4)
        tk.Label(f, text=label, bg=core.BG, fg=core.TXT, font=(core.FONT, 11),
                 anchor='e', width=26).pack(side='right', padx=(0, 10))
        box = tk.Frame(f, bg=core.BG)
        box.pack(side='right', fill='x', expand=True)
        if hint:
            tk.Label(box, text=hint, bg=core.BG, fg=core.MUTED,
                     font=(core.FONT, 8), anchor='e').pack(side='bottom', fill='x')
        return box

    def _entry(self, parent, value, width=18):
        e = tk.Entry(parent, width=width, bg=core.BG2, fg=core.TXT,
                     insertbackground=core.GREEN_L, relief='flat', bd=0,
                     justify='right', font=(core.FONT, 11), highlightthickness=1,
                     highlightbackground=core.BORDER, highlightcolor=core.GREEN)
        e.insert(0, '' if value is None else str(value))
        return e

    def _spin(self, parent, value, lo, hi):
        e = tk.Spinbox(parent, from_=lo, to=hi, width=8, bg=core.BG2, fg=core.TXT,
                       buttonbackground=core.BG3, insertbackground=core.GREEN_L,
                       relief='flat', bd=0, justify='center', font=(core.FONT, 11),
                       highlightthickness=1, highlightbackground=core.BORDER)
        e.delete(0, 'end')
        e.insert(0, str(value))
        return e

    def _check(self, parent, text, var):
        return ttk.Checkbutton(parent, text=text, variable=var,
                               style='Dark.TCheckbutton', cursor='hand2')

    def _text(self, parent, value, height=4):
        t = tk.Text(parent, height=height, bg=core.BG2, fg=core.TXT, bd=0,
                    insertbackground=core.GREEN_L, font=(core.FONT, 10),
                    padx=8, pady=6, wrap='word', highlightthickness=1,
                    highlightbackground=core.BORDER, highlightcolor=core.GREEN)
        t.insert('1.0', '\n'.join(value or []))
        return t

    def _section(self, parent, title):
        tk.Label(parent, text=title, bg=core.BG, fg=core.GREEN_L,
                 font=(core.FONT, 12, 'bold'), anchor='e').pack(fill='x', pady=(10, 2))
        tk.Frame(parent, bg=core.BORDER, height=1).pack(fill='x', pady=(0, 6))

    def _page(self, name):
        """تبويب قابل للتمرير حتى لا تُقصّ المحتويات على الشاشات الصغيرة."""
        outer = tk.Frame(self.content, bg=core.BG)
        canvas = tk.Canvas(outer, bg=core.BG, bd=0, highlightthickness=0,
                           yscrollincrement=18)
        sb = ttk.Scrollbar(outer, orient='vertical', command=canvas.yview,
                           style='Dark.Vertical.TScrollbar')
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side='left', fill='y')
        canvas.pack(side='right', fill='both', expand=True)

        inner = tk.Frame(canvas, bg=core.BG)
        win = canvas.create_window((6, 0), window=inner, anchor='nw')
        inner.bind('<Configure>',
                   lambda e: canvas.configure(scrollregion=canvas.bbox('all')))

        def resize(e):
            canvas.itemconfigure(win, width=max(1, e.width - 12))
            canvas.coords(win, 6, 0)
        canvas.bind('<Configure>', resize)
        self._canvases[name] = canvas
        return outer, inner

    # ------------------------------------------------------------ التبويبات
    def _tab_general(self):
        outer, f = self._page('general')
        self._section(f, 'التشغيل')
        self.v_startup = tk.BooleanVar(value=winapi.startup_enabled())
        self._check(f, 'تشغيل الفخم الصغير تلقائيًا مع ويندوز', self.v_startup).pack(anchor='e')
        self.v_top = tk.BooleanVar(value=bool(self.S.get('always_on_top', True)))
        self._check(f, 'إبقاء الشخصية فوق كل النوافذ', self.v_top).pack(anchor='e')
        self.v_full = tk.BooleanVar(value=bool(self.S.get('hide_on_fullscreen', True)))
        self._check(f, 'الاختفاء فقط أثناء لعبة بملء الشاشة', self.v_full).pack(anchor='e')

        self._section(f, 'الحجم والموضع')
        box = self._row(f, 'حجم الشخصية', '0.5 صغير — 1.0 عادي — 1.8 كبير')
        self.v_scale = tk.DoubleVar(value=float(self.S.get('pet_scale', 1.0) or 1.0))
        tk.Scale(box, from_=0.5, to=1.8, resolution=0.1, orient='horizontal',
                 variable=self.v_scale, bg=core.BG, fg=core.TXT, troughcolor=core.BG2,
                 highlightthickness=0, length=220, showvalue=True,
                 font=(core.FONT, 9)).pack(anchor='e')
        tk.Button(box, text='إعادة الشخصية لوسط الشاشة', command=self.pet.reset_position,
                  bg=core.BG2, fg=core.GREEN_L, relief='flat', bd=0, padx=10, pady=4,
                  font=(core.FONT, 9, 'bold'), cursor='hand2').pack(anchor='e', pady=(4, 0))

        self._section(f, 'التنبيهات')
        self.v_nag = tk.BooleanVar(value=bool(self.S.get('nag_enabled', True)))
        self._check(f, 'تنبيه الإلهاء أثناء المذاكرة', self.v_nag).pack(anchor='e')
        self.v_sound = tk.BooleanVar(value=bool(self.S.get('reminders_sound', True)))
        self._check(f, 'صوت التنبيه', self.v_sound).pack(anchor='e')

        q = self.S.get('quiet_hours') or {}
        self.v_quiet = tk.BooleanVar(value=bool(q.get('enabled')))
        self._check(f, 'وقت هادئ (بدون تنبيهات)', self.v_quiet).pack(anchor='e')
        row = tk.Frame(f, bg=core.BG)
        row.pack(anchor='e', pady=2)
        tk.Label(row, text='من', bg=core.BG, fg=core.MUTED,
                 font=(core.FONT, 9)).pack(side='right', padx=4)
        self.e_qs = self._entry(row, q.get('start', '23:00'), width=7)
        self.e_qs.pack(side='right')
        tk.Label(row, text='إلى', bg=core.BG, fg=core.MUTED,
                 font=(core.FONT, 9)).pack(side='right', padx=4)
        self.e_qe = self._entry(row, q.get('end', '06:00'), width=7)
        self.e_qe.pack(side='right')
        tk.Label(row, text='(24 ساعة)', bg=core.BG, fg=core.MUTED,
                 font=(core.FONT, 8)).pack(side='right', padx=6)
        return outer

    def _tab_study(self):
        outer, f = self._page('study')
        self._section(f, 'مؤقت بومودورو')
        self.e_pomo = self._spin(self._row(f, 'مدة جلسة المذاكرة (دقيقة)'), self.S.get('pomodoro_minutes', 25), 1, 180)
        self.e_pomo.pack(anchor='e')
        self.e_break = self._spin(self._row(f, 'مدة الاستراحة القصيرة (دقيقة)'), self.S.get('break_minutes', 5), 1, 60)
        self.e_break.pack(anchor='e')
        self.e_long = self._spin(self._row(f, 'مدة الاستراحة الطويلة (دقيقة)'), self.S.get('long_break_minutes', 15), 1, 120)
        self.e_long.pack(anchor='e')
        self.e_pet_sleep = self._spin(
            self._row(f, 'مدة نوم الشخصية (دقيقة)',
                      'المدة الافتراضية؛ تجاوزها بكتابة «نام 20»'),
            self.S.get('pet_sleep_minutes', 10), 1, 240)
        self.e_pet_sleep.pack(anchor='e')
        self.e_sessions = self._spin(self._row(f, 'جلسات قبل الاستراحة الطويلة'), self.S.get('sessions_before_long_break', 4), 1, 12)
        self.e_sessions.pack(anchor='e')

        self._section(f, 'الأهداف')
        self.e_goal = self._spin(self._row(f, 'هدف اليوم (دقيقة)'), self.S.get('daily_goal_minutes', 90), 5, 720)
        self.e_goal.pack(anchor='e')
        self.e_wgoal = self._spin(self._row(f, 'هدف الأسبوع (دقيقة)'), self.S.get('weekly_goal_minutes', 450), 30, 5000)
        self.e_wgoal.pack(anchor='e')

        self._section(f, 'المراقبة')
        self.v_strict = tk.BooleanVar(value=bool(self.S.get('strict_mode', True)))
        self._check(f, 'الوضع الصارم: إغلاق التطبيقات المشتتة فورًا أثناء المؤقت',
                    self.v_strict).pack(anchor='e')
        self.e_cool = self._spin(self._row(f, 'أقل مدة بين تنبيهين (ثانية)', 'افتراضي 10'),
                                 self.S.get('nag_cooldown_seconds', 10), 5, 1800)
        self.e_cool.pack(anchor='e')
        return outer

    def _tab_monitor(self):
        outer, f = self._page('monitor')
        self.v_monitor = tk.BooleanVar(value=bool(self.S.get('monitor_enabled', True)))
        self._check(f, 'مراقبة النافذة الأمامية واكتشاف التشتيت', self.v_monitor).pack(anchor='e', pady=(0, 4))

        self._section(f, 'تطبيقات مشتتة (اسم العملية، سطر لكل واحد)')
        self.t_distract = self._text(f, self.S.get('distract_exes'), height=5)
        self.t_distract.pack(fill='x')

        self._section(f, 'استثناءات الإغلاق (اسم العملية في كل سطر)')
        self.t_allowed = self._text(f, self.S.get('allowed_exes'), height=5)
        self.t_allowed.pack(fill='x')

        self._section(f, 'كلمات مشتتة في عنوان المتصفح')
        self.t_words = self._text(f, self.S.get('distract_words'), height=3)
        self.t_words.pack(fill='x')

        self._section(f, 'ألعاب تُخفي الشخصية بملء الشاشة (اسم العملية في كل سطر)')
        self.t_games = self._text(f, self.S.get('fullscreen_game_exes'), height=4)
        self.t_games.pack(fill='x')

        self._section(f, 'التطبيقات المفتوحة الآن — انقر نقرًا مزدوجًا لإضافته للمشتتات')
        wrap = tk.Frame(f, bg=core.BG)
        wrap.pack(fill='x')
        self.lb_running = tk.Listbox(wrap, height=5, bg=core.BG2, fg=core.TXT,
                                     selectbackground=core.GREEN_D, bd=0,
                                     relief='flat', highlightthickness=0,
                                     font=(core.FONT, 10), justify='right')
        self.lb_running.pack(side='right', fill='both', expand=True)
        sb = ttk.Scrollbar(wrap, command=self.lb_running.yview,
                           style='Dark.Vertical.TScrollbar')
        sb.pack(side='left', fill='y')
        self.lb_running.config(yscrollcommand=sb.set)
        self.lb_running.bind('<Double-Button-1>', self._add_running)
        tk.Button(f, text='تحديث القائمة', command=self._load_running,
                  bg=core.BG2, fg=core.GREEN_L, relief='flat', bd=0, padx=10, pady=4,
                  font=(core.FONT, 9, 'bold'), cursor='hand2').pack(anchor='e', pady=4)
        return outer

    ENGINE_UI = (
        ('auto', 'تلقائي (موصى به)'),
        ('bundled', 'مدمج — llama.cpp'),
        ('ollama', 'Ollama'),
        ('server', 'خادم محلي (LM Studio)'),
    )

    def _tab_ai(self):
        outer, f = self._page('ai')
        self._section(f, 'الذكاء الاصطناعي المحلي')
        self.v_ai = tk.BooleanVar(value=bool(self.S.get('ai_enabled', True)))
        self._check(f, 'تفعيل المحادثة الذكية المحلية', self.v_ai).pack(anchor='e', pady=(0, 4))
        tk.Label(f, text='يعمل بالكامل على جهازك: بدون إنترنت وبدون حساب وبدون مفتاح API. '
                         'يُلزَم البرنامج بالعناوين المحلية فقط (127.0.0.1 / localhost). '
                         'ينزل المحرك والموديل مرة واحدة (0.5–2.6GB حسب اختيارك) ثم يعمل دائمًا. '
                         'اسأل عن مواضيع عامة، وعدد الرسائل غير محدود؛ يحتفظ البرنامج بالسجل كاملًا، '
                         'بينما يرسل للموديل أحدث ما يتسع له سياقه.',
                 bg=core.BG, fg=core.MUTED, font=(core.FONT, 9), anchor='e',
                 justify='right', wraplength=560).pack(fill='x', pady=(0, 6))

        self._engine_codes = [c for c, _ in self.ENGINE_UI]
        self._engine_labels = {c: label for c, label in self.ENGINE_UI}
        box = self._row(f, 'المحرك', 'تلقائي يختار الأفضل المتاح على جهازك')
        self.v_engine = tk.StringVar(value=self._engine_labels.get(
            str(self.S.get('ai_engine') or 'auto'), self.ENGINE_UI[0][1]))
        self.c_engine = ttk.Combobox(box, textvariable=self.v_engine,
                                     values=tuple(label for _, label in self.ENGINE_UI),
                                     state='readonly', width=34, justify='right',
                                     style='Dark.TCombobox')
        self.c_engine.pack(anchor='e')
        self.c_engine.bind('<<ComboboxSelected>>', self._engine_changed)

        self._preset_labels = {k: v['label'] for k, v in local_ai.MODEL_PRESETS.items()}
        box = self._row(f, 'الموديل المدمج', 'الأول موصى به لأغلب الأجهزة')
        self.v_preset = tk.StringVar(value=self._preset_labels.get(
            str(self.S.get('ai_model_key') or ''), self._preset_labels[local_ai.DEFAULT_MODEL_KEY]))
        self.c_preset = ttk.Combobox(box, textvariable=self.v_preset,
                                     values=tuple(self._preset_labels.values()),
                                     state='readonly', width=38, justify='right',
                                     style='Dark.TCombobox')
        self.c_preset.pack(anchor='e')

        box = self._row(f, 'مسار موديل مخصص', 'اختياري: أي ملف .gguf على جهازك')
        self.e_path = self._entry(box, self.S.get('ai_model_path', ''), width=40)
        self.e_path.pack(anchor='e')
        b = tk.Frame(box, bg=core.BG)
        b.pack(anchor='e', pady=3)
        tk.Button(b, text='استعراض', command=self._browse_model, bg=core.BG2,
                  fg=core.GREEN_L, relief='flat', bd=0, padx=8, pady=3,
                  font=(core.FONT, 9), cursor='hand2').pack(side='right', padx=3)
        tk.Button(b, text='فتح مجلد الموديلات', command=self._open_models_dir,
                  bg=core.BG2, fg=core.TXT, relief='flat', bd=0, padx=8, pady=3,
                  font=(core.FONT, 9), cursor='hand2').pack(side='right', padx=3)

        box = self._row(f, 'رابط الخادم المحلي', 'Ollama أو LM Studio على هذا الجهاز')
        self.e_base = self._entry(box, self.S.get('ai_base_url', local_ai.DEFAULT_OLLAMA_BASE),
                                  width=40)
        self.e_base.pack(anchor='e')
        box = self._row(f, 'اسم الموديل في الخادم', 'مثل qwen2.5:3b في Ollama')
        self.e_model = self._entry(box, self.S.get('ai_model', local_ai.DEFAULT_OLLAMA_MODEL),
                                   width=28)
        self.e_model.pack(anchor='e')

        self._section(f, 'التجهيز والحالة')
        self._ttk.configure('Local.Horizontal.TProgressbar', troughcolor=core.BG2,
                            background=core.GREEN, bordercolor=core.BORDER,
                            lightcolor=core.GREEN, darkcolor=core.GREEN, thickness=12)
        self.prog = ttk.Progressbar(f, orient='horizontal', length=380,
                                    maximum=100, mode='determinate',
                                    style='Local.Horizontal.TProgressbar')
        self.prog.pack(anchor='e', pady=(2, 2))
        self.lbl_prog = tk.Label(f, text='', bg=core.BG, fg=core.MUTED,
                                 font=(core.FONT, 9), anchor='e')
        self.lbl_prog.pack(fill='x')
        self.lbl_ai_state = tk.Label(f, text='', bg=core.BG, fg=core.MUTED,
                                     font=(core.FONT, 9), anchor='e', justify='right',
                                     wraplength=560)
        self.lbl_ai_state.pack(fill='x', pady=3)
        btns = tk.Frame(f, bg=core.BG)
        btns.pack(fill='x', pady=4)
        self.btn_setup = tk.Button(btns, text='تهيئة المحرك المحلي', command=self._setup_ai,
                                   bg=core.GREEN, fg='#05140b', relief='flat', bd=0,
                                   padx=12, pady=5, font=(core.FONT, 10, 'bold'),
                                   cursor='hand2')
        self.btn_setup.pack(side='right', padx=3)
        self.btn_cancel = tk.Button(btns, text='إلغاء التجهيز', command=self._cancel_ai,
                                    bg=core.BG2, fg=core.AMBER, relief='flat', bd=0,
                                    padx=10, pady=5, font=(core.FONT, 9),
                                    state='disabled', cursor='hand2')
        self.btn_cancel.pack(side='right', padx=3)
        self.btn_test = tk.Button(btns, text='اختبار المحرك', command=self._test_ai,
                                  bg=core.BG2, fg=core.GREEN_L, relief='flat', bd=0,
                                  padx=10, pady=5, font=(core.FONT, 9, 'bold'),
                                  cursor='hand2')
        self.btn_test.pack(side='right', padx=3)
        tk.Label(f, text='مجلد الموديلات (خارج OneDrive): ' + local_ai.MODELS_DIR,
                 bg=core.BG, fg=core.MUTED, font=(core.FONT, 8), anchor='e',
                 justify='right', wraplength=560).pack(fill='x')

        box = self._row(f, 'إبداعية الرد', '0.1 دقيق — 1.5 حيوي')
        self.v_temp = tk.DoubleVar(value=float(self.S.get('ai_temperature', 0.5) or 0.5))
        tk.Scale(box, from_=0.1, to=1.5, resolution=0.1, orient='horizontal',
                 variable=self.v_temp, bg=core.BG, fg=core.TXT, troughcolor=core.BG2,
                 highlightthickness=0, length=200, font=(core.FONT, 9)).pack(anchor='e')

        self._engine_changed()
        self._refresh_ai_state()
        return outer

    def _tab_about(self):
        outer, f = self._page('about')
        self._section(f, 'عن البرنامج')
        for txt in ('%s  v%s' % (core.APP_NAME, core.VERSION),
                    'رفيق مذاكرة ومحادثة على سطح المكتب — ويندوز 11',
                    'المطوّر والمالك: ' + core.DEV):
            tk.Label(f, text=txt, bg=core.BG, fg=core.TXT, font=(core.FONT, 11),
                     anchor='e').pack(fill='x', pady=2)

        try:
            from PIL import Image, ImageTk
            logo = Image.open(os.path.join(core.ASSETS, 'alf5m-logo.png')).convert('RGBA')
            logo.thumbnail((250, 150), Image.Resampling.LANCZOS)
            self.about_logo = ImageTk.PhotoImage(logo)
            tk.Label(f, image=self.about_logo, bg=core.BG).pack(anchor='center', pady=9)
        except Exception:
            self.about_logo = None

        self._section(f, 'مسارات')
        for label, path in (('مجلد التطبيق', core.BASE),
                            ('مجلد البيانات', core.DATA_DIR),
                            ('الإعدادات', core.SETTINGS_PATH),
                            ('سجل الأخطاء', core.ERROR_PATH),
                            ('مجلد الموديلات', local_ai.MODELS_DIR),
                            ('مجلد المحرك المحلي', local_ai.RUNTIME_DIR)):
            row = tk.Frame(f, bg=core.BG)
            row.pack(fill='x', pady=2)
            tk.Label(row, text=label, bg=core.BG, fg=core.MUTED,
                     font=(core.FONT, 9), width=14, anchor='e').pack(side='right')
            tk.Label(row, text=path, bg=core.BG, fg=core.TXT, font=(core.FONT, 8),
                     anchor='e', justify='right', wraplength=430).pack(
                         side='right', fill='x', expand=True)

        btns = tk.Frame(f, bg=core.BG)
        btns.pack(fill='x', pady=8)
        for label, cmd in (('فتح مجلد البيانات', lambda: winapi.startfile(core.DATA_DIR)),
                           ('فتح سجل الأخطاء', self._open_log),
                           ('فحص Focus To-Do', self._check_focus),
                           ('استعادة الإعدادات الافتراضية', self._reset)):
            tk.Button(btns, text=label, command=cmd, bg=core.BG2, fg=core.GREEN_L,
                      relief='flat', bd=0, padx=10, pady=5,
                      font=(core.FONT, 9, 'bold'), cursor='hand2').pack(side='right', padx=3)
        self.lbl_focus = tk.Label(f, text='', bg=core.BG, fg=core.MUTED,
                                  font=(core.FONT, 9), anchor='e', justify='right',
                                  wraplength=560)
        self.lbl_focus.pack(fill='x')

        self._section(f, 'ملاحظة')
        tk.Label(f, text='Focus To-Do تطبيق خارجي. البرنامج يفتحه ويساعده في المذاكرة، '
                         'لكن لا يزامن مهامه تلقائيًا لأن ذلك يحتاج صلاحية واجهة برمجية غير متاحة.',
                 bg=core.BG, fg=core.MUTED, font=(core.FONT, 9), anchor='e',
                 justify='right', wraplength=560).pack(fill='x')
        return outer

    # ------------------------------------------------------------ أحداث
    def show_tab(self, name):
        for n, fr in self.frames.items():
            fr.pack_forget()
            self.nav[n].config(bg=core.BG2, fg=core.TXT)
        self.frames[name].pack(fill='both', expand=True)
        self.nav[name].config(bg=core.GREEN_D, fg='white')
        self._active = name
        canvas = self._canvases.get(name)
        if canvas is not None:
            canvas.yview_moveto(0)
        if name == 'monitor' and not self.lb_running.size():
            self._load_running()

    def _on_wheel(self, event):
        """يمرّر صفحة الإعدادات، ويترك التمرير الداخلي للنصوص والقوائم."""
        if not self.shown:
            return
        try:
            if event.widget.winfo_class() in ('Text', 'Listbox', 'Spinbox', 'TCombobox'):
                return
        except Exception:
            pass
        canvas = self._canvases.get(self._active)
        if canvas is None:
            return
        try:
            step = -1 if event.delta > 0 else 1
            canvas.yview_scroll(step, 'units')
        except Exception:
            pass

    def _open_log(self):
        if os.path.exists(core.ERROR_PATH):
            winapi.startfile(core.ERROR_PATH)
        else:
            messagebox.showinfo(core.APP_NAME, 'ما فيه أخطاء مسجلة.', parent=self.win)

    def _check_focus(self):
        self.lbl_focus.config(text='جاري الفحص…', fg=core.MUTED)
        self.win.update_idletasks()
        found = []
        try:
            for k, path in winapi.start_menu_items():
                if 'focus' in k or 'فوكس' in k:
                    found.append(os.path.basename(path))
        except Exception:
            pass
        try:
            for a in winapi.store_apps():
                n = (a.get('Name') or '').lower()
                if 'focus' in n:
                    found.append(a.get('Name'))
        except Exception:
            pass
        found = sorted(set(found))
        if found:
            self.lbl_focus.config(text='لقيت: ' + '، '.join(found[:4]) +
                                  '\nتقدر تفتحه بالأمر: افتح Focus To-Do', fg=core.GREEN_L)
        else:
            self.lbl_focus.config(text='ما لقيته مثبتًا. ثبّته من Microsoft Store أو موقعه، '
                                       'وبعدها الأمر «افتح Focus To-Do» بيشتغل.',
                                  fg=core.AMBER)

    def _reset(self):
        if not messagebox.askyesno(core.APP_NAME,
                                   'استعادة كل الإعدادات الافتراضية؟ (الإحصائيات ما تتأثر)',
                                   parent=self.win):
            return
        previous_startup = winapi.startup_value()
        if previous_startup:
            ok, err = winapi.set_startup(False)
            if not ok:
                self.status.config(text='تعذر إيقاف التشغيل التلقائي: ' + err, fg=core.RED)
                return
        if not brain.save_settings(core.DATA_DIR, brain.DEFAULT_SETTINGS):
            if previous_startup:
                winapi.restore_startup(previous_startup)
            self.status.config(text='تعذر حفظ الإعدادات الافتراضية.', fg=core.RED)
            return
        try:
            ai.restart_engine()
        except Exception:
            pass
        self.pet.reload_settings()
        self.hide()
        self.win.destroy()
        self.pet.settings = None
        self.pet.open_settings()

    def _browse_model(self):
        path = filedialog.askopenfilename(
            parent=self.win, title='اختر موديل GGUF',
            filetypes=[('موديل GGUF', '*.gguf'), ('كل الملفات', '*.*')])
        if path:
            self.e_path.delete(0, 'end')
            self.e_path.insert(0, path)
            self._refresh_ai_state()

    def _open_models_dir(self):
        try:
            os.makedirs(local_ai.MODELS_DIR, exist_ok=True)
            winapi.startfile(local_ai.MODELS_DIR)
        except Exception as e:
            core.log_error('settings.open_models_dir: %r' % e)

    def _load_running(self):
        self.lb_running.delete(0, 'end')
        self.lb_running.insert('end', 'جاري التحميل…')

        def work():
            apps = winapi.running_apps(force=True)
            try:
                self.win.after(0, lambda: self._fill_running(apps))
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _fill_running(self, apps):
        try:
            self.lb_running.delete(0, 'end')
            if not apps:
                self.lb_running.insert('end', 'ما فيه تطبيقات مفتوحة الآن')
            for a in apps:
                self.lb_running.insert('end', a)
        except Exception:
            pass

    def _add_running(self, _e=None):
        sel = self.lb_running.curselection()
        if not sel:
            return
        name = self.lb_running.get(sel[0]).strip().lower()
        if not name or not name.endswith('.exe'):
            return
        cur = self.t_distract.get('1.0', 'end').strip()
        if name in [x.strip().lower() for x in cur.splitlines()]:
            return
        self.t_distract.insert('end', ('\n' if cur else '') + name)

    # ------------------------------------------------------------ AI
    def _engine_code(self):
        label = self.v_engine.get()
        for code, text in self.ENGINE_UI:
            if text == label:
                return code
        return 'auto'

    def _preset_key(self):
        label = self.v_preset.get()
        for key, meta in local_ai.MODEL_PRESETS.items():
            if meta['label'] == label:
                return key
        return local_ai.DEFAULT_MODEL_KEY

    def _engine_changed(self, _event=None):
        code = self._engine_code()
        path_on = code in ('auto', 'bundled')
        srv_on = code in ('auto', 'ollama', 'server')
        try:
            self.e_path.config(state='normal' if path_on else 'disabled')
        except Exception:
            pass
        try:
            self.c_preset.config(state='readonly' if path_on else 'disabled')
        except Exception:
            pass
        for w in (self.e_base, self.e_model):
            try:
                w.config(state='normal' if srv_on else 'disabled')
            except Exception:
                pass
        self._refresh_ai_state()

    def _form_settings(self):
        s = dict(self.S)
        s['ai_enabled'] = bool(self.v_ai.get())
        s['ai_provider'] = 'local'
        s['ai_engine'] = self._engine_code()
        s['ai_model_key'] = self._preset_key()
        s['ai_model_path'] = self.e_path.get().strip()
        s['ai_base_url'] = self.e_base.get().strip()
        s['ai_model'] = self.e_model.get().strip()
        s['ai_temperature'] = round(float(self.v_temp.get()), 2)
        return brain.normalize_settings(s)

    def _refresh_ai_state(self):
        try:
            s = self._form_settings()
            st = local_ai.status(s)
            self.lbl_ai_state.config(text=local_ai.status_text(s),
                                     fg=(core.GREEN_L if st['ready'] else core.MUTED))
        except Exception:
            pass

    def _setup_ai(self):
        if self._ai_busy:
            return
        self._ai_busy = True
        self._ai_cancel = threading.Event()
        self._ai_last = 0.0
        self.btn_setup.config(state='disabled')
        self.btn_test.config(state='disabled')
        self.btn_cancel.config(state='normal')
        self.prog['value'] = 0
        self.lbl_prog.config(text='يبدأ التجهيز…')
        self.lbl_ai_state.config(text='جاري تنزيل المحرك والموديل. قد يأخذ دقائق حسب سرعة '
                                      'الإنترنت، وبعدها يعمل بدون إنترنت نهائيًا.',
                                 fg=core.AMBER)
        s = self._form_settings()

        def progress(phase, done, total):
            now = time.time()
            if now - self._ai_last < 0.2 and done != total:
                return
            self._ai_last = now
            try:
                self.win.after(0, lambda: self._ai_progress(phase, done, total))
            except Exception:
                pass

        def work():
            try:
                local_ai.install(s, progress=progress, cancel=self._ai_cancel)
                self.win.after(0, self._ai_setup_done)
            except local_ai.Cancelled:
                self.win.after(0, lambda: self._ai_setup_failed('أُلغي التجهيز.', True))
            except Exception as e:
                core.log_error('settings.setup_ai: %r' % e)
                msg = str(e)
                self.win.after(0, lambda: self._ai_setup_failed(msg, False))

        threading.Thread(target=work, daemon=True).start()

    def _ai_progress(self, phase, done, total):
        if total:
            pct = max(0, min(100, int(done * 100 / total)))
            self.prog['value'] = pct
            self.lbl_prog.config(text='%s: %d%%  (%s / %s)' % (
                phase, pct, local_ai._mb(done), local_ai._mb(total)))
        else:
            self.lbl_prog.config(text='%s…' % phase)
            self.lbl_ai_state.config(text='جاري تجهيز %s…' % phase, fg=core.AMBER)

    def _ai_setup_done(self):
        self._ai_busy = False
        self.btn_setup.config(state='normal')
        self.btn_test.config(state='normal')
        self.btn_cancel.config(state='disabled')
        self.prog['value'] = 100
        self.lbl_prog.config(text='تم التجهيز ✓')
        s = self._form_settings()
        local_ai.status(s, refresh=True)
        self._refresh_ai_state()

    def _ai_setup_failed(self, msg, cancelled):
        self._ai_busy = False
        self.btn_setup.config(state='normal')
        self.btn_test.config(state='normal')
        self.btn_cancel.config(state='disabled')
        self.prog['value'] = 0
        self.lbl_prog.config(text='')
        self.lbl_ai_state.config(
            text=('أُلغي التجهيز.' if cancelled else 'تعذر التجهيز: ' + str(msg)[:300]),
            fg=(core.MUTED if cancelled else core.RED))

    def _cancel_ai(self):
        if self._ai_cancel is not None:
            self._ai_cancel.set()
            self.lbl_prog.config(text='جاري الإلغاء…')

    def _test_ai(self):
        if self._ai_busy:
            return
        self.btn_test.config(state='disabled')
        self.btn_setup.config(state='disabled')
        self.lbl_ai_state.config(text='جاري تشغيل المحرك واختباره… أول تشغيل قد يستغرق دقيقة.',
                                 fg=core.MUTED)
        s = self._form_settings()

        def work():
            text, err = ai.test(s)

            def done():
                self.btn_test.config(state='normal')
                self.btn_setup.config(state='normal')
                if err:
                    self.lbl_ai_state.config(text='فشل الاختبار: ' + err, fg=core.RED)
                else:
                    self.lbl_ai_state.config(text='نجح الاختبار ✓ (%s)' % (text or 'جاهز'),
                                             fg=core.GREEN_L)
            try:
                self.win.after(0, done)
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------ حفظ
    def _int(self, widget, label, lo, hi, errors):
        raw = widget.get().strip()
        try:
            v = int(float(raw))
        except Exception:
            errors.append('%s: لازم رقم' % label)
            return None
        if not (lo <= v <= hi):
            errors.append('%s: بين %d و%d' % (label, lo, hi))
            return None
        return v

    @staticmethod
    def _lines(text):
        out = []
        for line in text.replace(',', '\n').splitlines():
            v = line.strip().lower()
            if v and v not in out:
                out.append(v)
        return out

    def save(self):
        errors = []
        S = dict(self.S)

        pomo = self._int(self.e_pomo, 'مدة الجلسة', 1, 180, errors)
        brk = self._int(self.e_break, 'الاستراحة', 1, 60, errors)
        longb = self._int(self.e_long, 'الاستراحة الطويلة', 1, 120, errors)
        pet_sleep = self._int(self.e_pet_sleep, 'مدة نوم الشخصية', 1, 240, errors)
        sess = self._int(self.e_sessions, 'عدد الجلسات', 1, 12, errors)
        goal = self._int(self.e_goal, 'هدف اليوم', 5, 720, errors)
        wgoal = self._int(self.e_wgoal, 'هدف الأسبوع', 30, 5000, errors)
        cool = self._int(self.e_cool, 'مدة التنبيه', 5, 1800, errors)

        qs = self.e_qs.get().strip()
        qe = self.e_qe.get().strip()
        for v, name in ((qs, 'بداية الوقت الهادئ'), (qe, 'نهاية الوقت الهادئ')):
            try:
                h, m = [int(x) for x in v.split(':')]
                assert 0 <= h <= 23 and 0 <= m <= 59
            except Exception:
                errors.append('%s: استخدم صيغة 23:00' % name)

        base = self.e_base.get().strip()
        if base and not local_ai.is_local_url(base):
            errors.append('رابط الخادم لازم يكون محليًا: 127.0.0.1 أو localhost فقط')
        path = self.e_path.get().strip()
        if path and not path.lower().endswith('.gguf'):
            errors.append('مسار الموديل لازم ينتهي بـ .gguf')

        if errors:
            self.status.config(text=' • '.join(errors[:3]), fg=core.RED)
            return

        S.update({
            'pomodoro_minutes': pomo,
            'break_minutes': brk,
            'long_break_minutes': longb,
            'pet_sleep_minutes': pet_sleep,
            'sessions_before_long_break': sess,
            'daily_goal_minutes': goal,
            'weekly_goal_minutes': wgoal,
            'nag_cooldown_seconds': cool,
            'nag_enabled': bool(self.v_nag.get()),
            'strict_mode': bool(self.v_strict.get()),
            'reminders_sound': bool(self.v_sound.get()),
            'monitor_enabled': bool(self.v_monitor.get()),
            'always_on_top': bool(self.v_top.get()),
            'hide_on_fullscreen': bool(self.v_full.get()),
            'pet_scale': round(float(self.v_scale.get()), 2),
            'quiet_hours': {'enabled': bool(self.v_quiet.get()),
                            'start': qs or '23:00', 'end': qe or '06:00'},
            'distract_exes': self._lines(self.t_distract.get('1.0', 'end')),
            'allowed_exes': self._lines(self.t_allowed.get('1.0', 'end')),
            'distract_words': self._lines(self.t_words.get('1.0', 'end')),
            'fullscreen_game_exes': self._lines(self.t_games.get('1.0', 'end')),
            'ai_enabled': bool(self.v_ai.get()),
            'ai_provider': 'local',
            'ai_engine': self._engine_code(),
            'ai_model_key': self._preset_key(),
            'ai_model_path': path,
            'ai_base_url': base or local_ai.DEFAULT_OLLAMA_BASE,
            'ai_model': self.e_model.get().strip() or local_ai.DEFAULT_OLLAMA_MODEL,
            'ai_temperature': round(float(self.v_temp.get()), 2),
            'first_run': False,
        })
        S = brain.normalize_settings(S)

        # التشغيل مع ويندوز: نطبّق فقط إذا تغيّرت الحالة
        want = bool(self.v_startup.get())
        current_startup = winapi.startup_value()
        startup_changed = False
        if want:
            if current_startup != winapi.startup_command():
                ok, err = winapi.set_startup(True)
                if not ok:
                    self.status.config(text='تعذر ضبط التشغيل التلقائي: ' + err, fg=core.RED)
                    return
                startup_changed = True
        elif current_startup:
            ok, err = winapi.set_startup(False)
            if not ok:
                self.status.config(text='تعذر إيقاف التشغيل التلقائي: ' + err, fg=core.RED)
                return
            startup_changed = True
        S['startup_enabled'] = want

        if not brain.save_settings(core.DATA_DIR, S):
            if startup_changed:
                winapi.restore_startup(current_startup)
            self.status.config(text='تعذر حفظ الإعدادات. شوف error.log', fg=core.RED)
            return
        self.S = S
        try:
            ai.restart_engine()
        except Exception:
            pass
        self.pet.reload_settings(S)
        self.status.config(text='تم الحفظ ✓', fg=core.GREEN_L)
        self.win.after(350, self.hide)

    # ------------------------------------------------------------ إظهار
    def show(self):
        p = self.pet
        p.bubble.hide()
        p.panel.hide()
        # لا نخفي النافذة الجذر: إخفاؤها يخفي نوافذ Toplevel التابعة لها.
        # ننزّل الشخصية خلف نافذة الإعدادات بدل ذلك.
        try:
            p.root.attributes('-topmost', False)
        except Exception:
            pass
        self.win.update_idletasks()
        w, h = 840, 660
        area = winapi.monitor_work_area(int(p.x), int(p.y))
        x = max(area[0] + 10, min(int(p.x + p.PW / 2 - w / 2), area[2] - w - 10))
        y = max(area[1] + 10, min(int(p.y + p.PH / 2 - h / 2), area[3] - h - 10))
        self.win.geometry('%dx%d+%d+%d' % (w, h, x, y))
        try:
            self.win.attributes('-topmost', True)
        except Exception:
            pass
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()
        self.win.after_idle(lambda: winapi.set_dark_titlebar(self.win))
        self._refresh_ai_state()
        self.shown = True
        self.status.config(text='')
        try:
            self.win.bind_all('<MouseWheel>', self._on_wheel)
        except Exception:
            pass

    def hide(self):
        self.shown = False
        try:
            self.win.unbind_all('<MouseWheel>')
        except Exception:
            pass
        self.win.withdraw()
        try:
            self.win.attributes('-topmost', False)
        except Exception:
            pass
        p = self.pet
        try:
            p.root.attributes('-topmost', bool(p.S.get('always_on_top', True)))
        except Exception:
            pass
        self._pet_was_visible = False
