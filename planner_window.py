# -*- coding: utf-8 -*-
"""نافذة المهام والتقويم والمكافآت."""
import calendar
import datetime
import os
import tkinter as tk
from tkinter import messagebox, ttk

import core
import winapi
import planner


class PlannerWindow:
    def __init__(self, pet):
        self.pet = pet
        self.base = core.DATA_DIR
        self.month = datetime.date.today().replace(day=1)
        self.selected_day = datetime.date.today()
        self.current_page = 'tasks'
        self.logo = None
        self.selected_task_id = None

        self.win = tk.Toplevel(pet.root)
        self.win.title('المهام والتقويم — ' + core.APP_NAME)
        self.win.configure(bg=core.BG)
        self.win.geometry('900x700')
        self.win.minsize(760, 620)
        self.win.attributes('-topmost', True)
        self._ttk = ttk.Style(self.win)
        try:
            self._ttk.theme_use('clam')
            self._ttk.configure('Planner.Vertical.TScrollbar', width=10,
                                background='#34564a', troughcolor=core.BG,
                                bordercolor=core.BG, arrowcolor=core.SILVER,
                                darkcolor='#34564a', lightcolor='#34564a', relief='flat')
            self._ttk.map('Planner.Vertical.TScrollbar',
                          background=[('active', core.GREEN_D)])
            self._ttk.configure('Planner.Horizontal.TProgressbar',
                                troughcolor=core.BG3, background=core.GREEN,
                                bordercolor=core.BG2, lightcolor=core.GREEN,
                                darkcolor=core.GREEN, thickness=12)
        except Exception:
            pass
        try:
            self.win.iconbitmap(os.path.join(core.ASSETS, 'icon.ico'))
        except Exception:
            pass
        self.win.protocol('WM_DELETE_WINDOW', self.close)

        self._build_header()
        self._build_nav()
        self.pages = {}
        self._build_tasks()
        self._build_calendar()
        self._build_rewards()
        self.show_page('tasks')
        self.win.after_idle(lambda: winapi.set_dark_titlebar(self.win))

    def _button(self, parent, text, command, primary=False):
        return tk.Button(parent, text=text, command=command,
                         bg=core.GREEN if primary else core.BG3,
                         fg='#05140b' if primary else core.GREEN_L,
                         activebackground=core.GREEN_L if primary else core.GREEN_D,
                         activeforeground='#05140b' if primary else 'white',
                         relief='flat', bd=0, padx=12, pady=7,
                         font=(core.FONT, 10, 'bold'), cursor='hand2',
                         highlightthickness=0, takefocus=True)

    def _build_header(self):
        head = tk.Frame(self.win, bg=core.BG2)
        head.pack(fill='x', padx=18, pady=(18, 14))
        brand = tk.Frame(head, bg=core.BG2)
        brand.pack(side='right', fill='x', expand=True, padx=18, pady=14)
        tk.Label(brand, text='مخططي الدراسي', bg=core.BG2, fg=core.GREEN_L,
                 font=(core.FONT, 20, 'bold'), anchor='e').pack(fill='x')
        tk.Label(brand, text='مساحة واحدة لمهامك ومواعيدك وتقدّمك',
                 bg=core.BG2, fg=core.SILVER, font=(core.FONT, 10),
                 anchor='e').pack(fill='x', pady=(5, 0))
        try:
            from PIL import Image, ImageTk
            image = Image.open(os.path.join(core.ASSETS, 'alf5m-logo.png')).convert('RGBA')
            image.thumbnail((124, 70), Image.Resampling.LANCZOS)
            self.logo = ImageTk.PhotoImage(image)
            tk.Label(head, image=self.logo, bg=core.BG2).pack(side='left', padx=18)
        except Exception:
            pass

    def _build_nav(self):
        self.nav = tk.Frame(self.win, bg=core.BG2,
                            highlightthickness=1, highlightbackground=core.BORDER)
        self.nav.pack(fill='x', padx=18, pady=(0, 12))
        self.nav_buttons = {}
        for key, label in (('tasks', 'المهام'), ('calendar', 'التقويم'),
                           ('rewards', 'التقدّم والمكافآت')):
            b = self._button(self.nav, label, lambda k=key: self.show_page(k))
            b.pack(side='right', padx=5, pady=5)
            self.nav_buttons[key] = b

    def _page(self, key):
        page = tk.Frame(self.win, bg=core.BG)
        self.pages[key] = page
        return page

    def _metric(self, parent, title, value='—', detail=''):
        card = tk.Frame(parent, bg=core.BG2, highlightthickness=1,
                        highlightbackground=core.BORDER)
        tk.Label(card, text=title, bg=core.BG2, fg=core.MUTED,
                 font=(core.FONT, 9, 'bold'), anchor='e').pack(fill='x', padx=13, pady=(10, 1))
        value_label = tk.Label(card, text=value, bg=core.BG2, fg=core.SILVER,
                               font=(core.FONT, 19, 'bold'), anchor='e')
        value_label.pack(fill='x', padx=13)
        if detail:
            tk.Label(card, text=detail, bg=core.BG2, fg=core.MUTED,
                     font=(core.FONT, 8), anchor='e').pack(fill='x', padx=13, pady=(0, 10))
        else:
            tk.Frame(card, bg=core.BG2, height=9).pack()
        return card, value_label

    def _build_tasks(self):
        page = self._page('tasks')
        heading = tk.Frame(page, bg=core.BG)
        heading.pack(fill='x', padx=4, pady=(2, 10))
        tk.Label(heading, text='مهامك', bg=core.BG, fg=core.TXT,
                 font=(core.FONT, 16, 'bold'), anchor='e').pack(fill='x')
        tk.Label(heading, text='رتّب الأولويات وأنجزها خطوة بخطوة', bg=core.BG,
                 fg=core.MUTED, font=(core.FONT, 9), anchor='e').pack(fill='x', pady=(2, 0))

        metrics = tk.Frame(page, bg=core.BG)
        metrics.pack(fill='x', padx=0, pady=(0, 12))
        self.pending_card, self.pending_value = self._metric(metrics, 'قيد الإنجاز', '0')
        self.today_card, self.today_value = self._metric(metrics, 'موعدها اليوم', '0')
        self.done_card, self.done_value = self._metric(metrics, 'مكتملة', '0')
        for col, card in enumerate((self.pending_card, self.today_card, self.done_card)):
            card.pack(side='right', fill='both', expand=True, padx=(0 if col == 0 else 8, 0))

        add = tk.Frame(page, bg=core.BG2, highlightthickness=1,
                       highlightbackground=core.BORDER)
        add.pack(fill='x', pady=(0, 12))
        tk.Label(add, text='مهمة جديدة', bg=core.BG2, fg=core.GREEN_L,
                 font=(core.FONT, 10, 'bold'), anchor='e').pack(fill='x', padx=13, pady=(10, 3))
        fields = tk.Frame(add, bg=core.BG2)
        fields.pack(fill='x', padx=10, pady=(0, 10))
        self.task_title = tk.Entry(fields, bg=core.BG, fg=core.TXT,
                                   insertbackground=core.GREEN_L, bd=0,
                                   justify='right', font=(core.FONT, 11),
                                   highlightthickness=1, highlightbackground=core.BORDER,
                                   highlightcolor=core.GREEN)
        self.task_title.pack(side='right', fill='x', expand=True, padx=(0, 8), ipady=9)
        self.task_title.insert(0, 'اكتب مهمة جديدة...')
        self.task_title.bind('<FocusIn>', lambda _e: self._clear_placeholder(self.task_title,
                                                                             'اكتب مهمة جديدة...'))
        self.task_due = tk.Entry(fields, width=14, bg=core.BG, fg=core.MUTED,
                                 insertbackground=core.GREEN_L, bd=0, justify='center',
                                 font=(core.FONT, 10), highlightthickness=1,
                                 highlightbackground=core.BORDER, highlightcolor=core.GREEN)
        self.task_due.pack(side='right', padx=(0, 8), ipady=9)
        self.task_due.insert(0, 'DD/MM/YYYY')
        self.task_due.bind('<FocusIn>', lambda _e: self._clear_placeholder(self.task_due,
                                                                           'DD/MM/YYYY'))
        self._button(fields, 'إضافة', self.add_task, primary=True).pack(side='left', padx=(8, 0), ipady=2)

        list_head = tk.Frame(page, bg=core.BG)
        list_head.pack(fill='x', padx=4, pady=(0, 7))
        tk.Label(list_head, text='كل المهام', bg=core.BG, fg=core.SILVER,
                 font=(core.FONT, 11, 'bold'), anchor='e').pack(side='right')
        self.task_count = tk.Label(list_head, text='', bg=core.BG, fg=core.MUTED,
                                   font=(core.FONT, 9), anchor='w')
        self.task_count.pack(side='left')
        frame = tk.Frame(page, bg=core.BG)
        frame.pack(fill='both', expand=True)
        self.task_canvas = tk.Canvas(frame, bg=core.BG, bd=0, highlightthickness=0)
        scroll = ttk.Scrollbar(frame, orient='vertical', command=self.task_canvas.yview,
                               style='Planner.Vertical.TScrollbar')
        self.task_canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='left', fill='y')
        self.task_canvas.pack(side='right', fill='both', expand=True)
        self.task_rows = tk.Frame(self.task_canvas, bg=core.BG)
        self.task_rows_window = self.task_canvas.create_window(
            (0, 0), window=self.task_rows, anchor='nw')
        self.task_rows.bind('<Configure>', lambda _e: self.task_canvas.configure(
            scrollregion=self.task_canvas.bbox('all')))
        self.task_canvas.bind('<Configure>', lambda e: self.task_canvas.itemconfigure(
            self.task_rows_window, width=e.width))
        self.refresh_tasks()

    def _build_calendar(self):
        page = self._page('calendar')
        top = tk.Frame(page, bg=core.BG)
        top.pack(fill='x', padx=4, pady=(3, 9))
        self._button(top, 'الشهر التالي  ›', lambda: self.shift_month(1)).pack(side='left')
        self.month_label = tk.Label(top, bg=core.BG, fg=core.SILVER,
                                    font=(core.FONT, 15, 'bold'))
        self.month_label.pack(side='right', padx=14)
        self._button(top, '‹  الشهر السابق', lambda: self.shift_month(-1)).pack(side='right')

        self.days = tk.Frame(page, bg=core.BG)
        self.days.pack(fill='x', padx=3)
        self._draw_month()

        section = tk.Frame(page, bg=core.BG2)
        section.pack(fill='both', expand=True, padx=4, pady=(11, 0))
        self.selected_label = tk.Label(section, bg=core.BG2, fg=core.GREEN_L,
                                       font=(core.FONT, 12, 'bold'), anchor='e')
        self.selected_label.pack(fill='x', padx=14, pady=(12, 4))
        add = tk.Frame(section, bg=core.BG2)
        add.pack(fill='x', padx=10, pady=5)
        self.event_title = tk.Entry(add, bg=core.BG, fg=core.TXT,
                                    insertbackground=core.GREEN_L, bd=0,
                                    justify='right', font=(core.FONT, 11),
                                    highlightthickness=1, highlightbackground=core.BORDER)
        self.event_title.pack(side='right', fill='x', expand=True, padx=6, ipady=7)
        self.event_title.insert(0, 'موعد أو اختبار...')
        self.event_title.bind('<FocusIn>', lambda _e: self._clear_placeholder(self.event_title,
                                                                             'موعد أو اختبار...'))
        self.event_time = tk.Entry(add, width=8, bg=core.BG, fg=core.MUTED,
                                   insertbackground=core.GREEN_L, bd=0,
                                   justify='center', font=(core.FONT, 10),
                                   highlightthickness=1, highlightbackground=core.BORDER)
        self.event_time.pack(side='right', padx=5, ipady=7)
        self.event_time.insert(0, 'HH:MM')
        self.event_time.bind('<FocusIn>', lambda _e: self._clear_placeholder(self.event_time,
                                                                             'HH:MM'))
        self._button(add, 'إضافة موعد', self.add_event, primary=True).pack(side='left', padx=5)
        event_box = tk.Frame(section, bg=core.BG2)
        event_box.pack(fill='both', expand=True, padx=12, pady=(4, 6))
        event_scroll = ttk.Scrollbar(event_box, orient='vertical',
                                     style='Planner.Vertical.TScrollbar')
        self.event_list = tk.Listbox(event_box, bg=core.BG, fg=core.TXT,
                                     selectbackground=core.GREEN_D,
                                     selectforeground='white', relief='flat', bd=0,
                                     activestyle='none', font=(core.FONT, 10),
                                     justify='right', height=5, highlightthickness=0,
                                     yscrollcommand=event_scroll.set)
        event_scroll.config(command=self.event_list.yview)
        event_scroll.pack(side='left', fill='y')
        self.event_list.pack(side='right', fill='both', expand=True)
        actions = tk.Frame(section, bg=core.BG2)
        actions.pack(fill='x', padx=12, pady=(0, 8))
        self._button(actions, 'حذف الموعد المحدد', self.delete_event).pack(side='left')
        self.refresh_calendar()

    def _build_rewards(self):
        page = self._page('rewards')
        heading = tk.Frame(page, bg=core.BG)
        heading.pack(fill='x', padx=4, pady=(2, 10))
        tk.Label(heading, text='تقدّمك ومكافآتك', bg=core.BG, fg=core.TXT,
                 font=(core.FONT, 16, 'bold'), anchor='e').pack(fill='x')
        tk.Label(heading, text='كل إنجاز صغير يقرّبك من المستوى التالي',
                 bg=core.BG, fg=core.MUTED, font=(core.FONT, 9),
                 anchor='e').pack(fill='x', pady=(2, 0))

        card = tk.Frame(page, bg=core.BG2, highlightthickness=1,
                        highlightbackground=core.BORDER)
        card.pack(fill='x', pady=(0, 12))
        self.level_label = tk.Label(card, bg=core.BG2, fg=core.GREEN_L,
                                    font=(core.FONT, 22, 'bold'))
        self.level_label.pack(anchor='e', padx=20, pady=(18, 2))
        self.xp_label = tk.Label(card, bg=core.BG2, fg=core.SILVER,
                                 font=(core.FONT, 10), anchor='e')
        self.xp_label.pack(fill='x', padx=20, pady=(0, 8))
        self.xp_bar = ttk.Progressbar(card, orient='horizontal', mode='determinate',
                                      maximum=100, style='Planner.Horizontal.TProgressbar')
        self.xp_bar.pack(fill='x', padx=20, pady=(0, 18))

        stats = tk.Frame(page, bg=core.BG)
        stats.pack(fill='x', pady=(0, 12))
        self.sessions_card, self.sessions_value = self._metric(stats, 'جلسات مكتملة', '0')
        self.minutes_card, self.minutes_value = self._metric(stats, 'دقائق تركيز', '0')
        self.tasks_card, self.tasks_value = self._metric(stats, 'مهام منجزة', '0')
        self.total_card, self.total_value = self._metric(stats, 'إجمالي الخبرة', '0 XP')
        for col, item in enumerate((self.sessions_card, self.minutes_card,
                                    self.tasks_card, self.total_card)):
            item.pack(side='right', fill='both', expand=True,
                      padx=(0 if col == 0 else 7, 0))

        note = tk.Frame(page, bg=core.BG3, highlightthickness=1,
                        highlightbackground=core.BORDER)
        note.pack(fill='x')
        tk.Label(note, text='كيف تجمع النقاط؟', bg=core.BG3, fg=core.GREEN_L,
                 font=(core.FONT, 10, 'bold'), anchor='e').pack(fill='x', padx=14, pady=(11, 3))
        tk.Label(note, text='نقطة عن كل دقيقة في جلسة تركيز مكتملة، و10 نقاط عند إنجاز المهمة.',
                 bg=core.BG3, fg=core.SILVER, font=(core.FONT, 9),
                 justify='right', anchor='e', wraplength=740).pack(fill='x', padx=14, pady=(0, 11))
        self.refresh_rewards()

    def _clear_placeholder(self, entry, placeholder):
        if entry.get() == placeholder:
            entry.delete(0, 'end')
            entry.config(fg=core.TXT)

    def show_page(self, page):
        self.current_page = page
        for frame in self.pages.values():
            frame.pack_forget()
        self.pages[page].pack(fill='both', expand=True, padx=18, pady=(0, 16))
        for key, button in self.nav_buttons.items():
            button.configure(bg=core.GREEN if key == page else core.BG3,
                             fg='#05140b' if key == page else core.GREEN_L)
        if page == 'calendar':
            self._draw_month()
            self.refresh_calendar()
        elif page == 'rewards':
            self.refresh_rewards()

    def refresh_all(self):
        self.refresh_tasks()
        self._draw_month()
        self.refresh_calendar()
        self.refresh_rewards()

    def refresh_tasks(self):
        tasks = planner.load_data(self.base)['tasks']
        tasks.sort(key=lambda x: (bool(x.get('done')), x.get('due') or '9999-99-99',
                                  x.get('created') or ''))
        today = datetime.date.today().isoformat()
        pending = sum(not bool(x.get('done')) for x in tasks)
        completed = len(tasks) - pending
        due_today = sum(not bool(x.get('done')) and x.get('due') == today for x in tasks)
        self.pending_value.config(text=str(pending))
        self.today_value.config(text=str(due_today))
        self.done_value.config(text=str(completed))
        count = len(tasks)
        self.task_count.config(text=('لا توجد مهام' if count == 0 else
                                     'مهمة واحدة' if count == 1 else
                                     'مهمتان' if count == 2 else
                                     '%d مهام' % count if count < 11 else
                                     '%d مهمة' % count))
        for child in self.task_rows.winfo_children():
            child.destroy()
        if not tasks:
            empty = tk.Frame(self.task_rows, bg=core.BG2,
                             highlightthickness=1, highlightbackground=core.BORDER)
            empty.pack(fill='x', pady=4)
            tk.Label(empty, text='✦', bg=core.BG2, fg=core.GREEN_L,
                     font=(core.FONT, 22, 'bold')).pack(pady=(15, 2))
            tk.Label(empty, text='لا توجد مهام بعد', bg=core.BG2, fg=core.SILVER,
                     font=(core.FONT, 12, 'bold')).pack(pady=2)
            tk.Label(empty, text='أضف أول مهمة، وضع لها موعدًا إن أردت.',
                     bg=core.BG2, fg=core.MUTED, font=(core.FONT, 9)).pack(pady=(0, 15))
            return
        for task in tasks:
            done = bool(task.get('done'))
            row = tk.Frame(self.task_rows, bg=core.BG2,
                           highlightthickness=1, highlightbackground=core.BORDER)
            row.pack(fill='x', pady=4)
            actions = tk.Frame(row, bg=core.BG2)
            actions.pack(side='left', padx=11, pady=10)
            self._button(actions, 'حذف', lambda key=task['id']: self.delete_task(key)).pack(side='left')
            mark = 'تم' if done else 'إنجاز'
            self._button(actions, mark,
                         lambda key=task['id']: self.toggle_task(key),
                         primary=not done).pack(side='left', padx=(0, 7))
            content = tk.Frame(row, bg=core.BG2)
            content.pack(side='right', fill='both', expand=True, padx=12, pady=10)
            title_color = core.MUTED if done else core.TXT
            title_text = ('✓  ' if done else '') + task.get('title', '')
            tk.Label(content, text=title_text, bg=core.BG2, fg=title_color,
                     font=(core.FONT, 11, 'bold' if not done else 'normal'),
                     anchor='e', justify='right', wraplength=520).pack(fill='x')
            due = task.get('due')
            if due:
                try:
                    visible_due = datetime.date.fromisoformat(due).strftime('%d/%m/%Y')
                except ValueError:
                    visible_due = due
                if due == today:
                    due_text, due_color = 'موعد اليوم', core.AMBER
                elif due < today and not done:
                    due_text, due_color = 'متأخرة · ' + visible_due, core.RED
                else:
                    due_text, due_color = 'الموعد · ' + visible_due, core.MUTED
            else:
                due_text, due_color = 'بدون موعد محدد', core.MUTED
            tk.Label(content, text=due_text, bg=core.BG2, fg=due_color,
                     font=(core.FONT, 8), anchor='e').pack(fill='x', pady=(3, 0))

    def add_task(self):
        title = self.task_title.get().strip()
        due = self.task_due.get().strip()
        if due == 'DD/MM/YYYY':
            due = ''
        elif due:
            try:
                due = datetime.datetime.strptime(due, '%d/%m/%Y').date().isoformat()
            except ValueError:
                pass  # يقبل أيضًا التاريخ بصيغة ISO.
        try:
            planner.add_task(self.base, title, due)
        except ValueError as exc:
            text = (str(exc) if not title else
                    'تحقق من التاريخ: استخدم يوم/شهر/سنة، مثل 08/12/2026.')
            messagebox.showerror('المهمة', text, parent=self.win)
            return
        self.task_title.delete(0, 'end')
        self.task_due.delete(0, 'end')
        self.task_due.insert(0, 'DD/MM/YYYY')
        self.refresh_all()

    def toggle_task(self, task_id):
        data = planner.load_data(self.base)
        task = next((x for x in data['tasks'] if x['id'] == task_id), None)
        if not task:
            return
        was_done = bool(task.get('done'))
        planner.set_task_done(self.base, task_id, not was_done)
        if not was_done:
            self.pet.say('أحسنت! أنجزت مهمة وجمعت 10 نقاط.', 'laugh', timeout=4)
        self.refresh_all()

    def delete_task(self, task_id):
        data = planner.load_data(self.base)
        task = next((x for x in data['tasks'] if x['id'] == task_id), None)
        if not task:
            return
        if not messagebox.askyesno('حذف المهمة', 'هل تريد حذف «%s»؟' % task.get('title', ''),
                                   parent=self.win):
            return
        planner.delete_task(self.base, task_id)
        self.refresh_all()

    def shift_month(self, delta):
        month_index = self.month.year * 12 + self.month.month - 1 + delta
        year, month = divmod(month_index, 12)
        self.month = datetime.date(year, month + 1, 1)
        last_day = calendar.monthrange(self.month.year, self.month.month)[1]
        self.selected_day = self.month.replace(day=min(self.selected_day.day, last_day))
        self._draw_month()
        self.refresh_calendar()

    def _draw_month(self):
        if not hasattr(self, 'days'):
            return
        for child in self.days.winfo_children():
            child.destroy()
        names = ('اثن', 'ثلا', 'أرب', 'خمي', 'جمع', 'سبت', 'أحد')
        self.month_label.config(text='%s %d' % (
            ('يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو',
             'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر')[self.month.month - 1],
            self.month.year))
        data = planner.load_data(self.base)
        marked = {x.get('date') for x in data['events']}
        marked.update(x.get('due') for x in data['tasks'] if x.get('due') and not x.get('done'))
        for col, label in enumerate(names):
            tk.Label(self.days, text=label, bg=core.BG, fg=core.MUTED,
                     font=(core.FONT, 9, 'bold')).grid(row=0, column=col, sticky='ew', pady=3)
            self.days.grid_columnconfigure(col, weight=1, uniform='calendar')
        for row, week in enumerate(calendar.monthcalendar(self.month.year, self.month.month), 1):
            for col, day in enumerate(week):
                if not day:
                    tk.Label(self.days, text='', bg=core.BG).grid(row=row, column=col, sticky='nsew')
                    continue
                current = datetime.date(self.month.year, self.month.month, day)
                key = current.isoformat()
                text = str(day) + ('  •' if key in marked else '')
                selected = current == self.selected_day
                b = tk.Button(self.days, text=text,
                              command=lambda d=current: self.select_day(d),
                              bg=core.GREEN_D if selected else core.BG2,
                              fg='white' if selected else (core.GREEN_L if key in marked else core.TXT),
                              activebackground=core.GREEN_D, activeforeground='white',
                              relief='flat', bd=0, font=(core.FONT, 10, 'bold' if selected else 'normal'),
                              height=2, cursor='hand2', highlightthickness=1,
                              highlightbackground=core.BORDER)
                b.grid(row=row, column=col, sticky='nsew', padx=2, pady=2)
                self.days.grid_rowconfigure(row, weight=1)

    def select_day(self, day):
        self.selected_day = day
        self._draw_month()
        self.refresh_calendar()

    def refresh_calendar(self):
        if not hasattr(self, 'event_list'):
            return
        self.selected_label.config(text='مواعيد ومهام يوم %s' % self.selected_day.strftime('%d/%m/%Y'))
        self.event_list.delete(0, 'end')
        self.event_rows = []
        data = planner.load_data(self.base)
        events = [x for x in data['events'] if x.get('date') == self.selected_day.isoformat()]
        events.sort(key=lambda x: x.get('time') or '99:99')
        for event in events:
            at = (event.get('time') + '  ·  ') if event.get('time') else ''
            self.event_list.insert('end', 'موعد  |  %s%s' % (at, event.get('title', '')))
            self.event_rows.append(('event', event['id']))
        tasks = [x for x in data['tasks'] if x.get('due') == self.selected_day.isoformat()]
        for task in tasks:
            mark = '✓' if task.get('done') else '○'
            self.event_list.insert('end', 'مهمة  |  %s  %s' % (mark, task.get('title', '')))
            self.event_rows.append(('task', task['id']))
        if not self.event_rows:
            self.event_list.insert('end', 'لا توجد مواعيد أو مهام لهذا اليوم.')
            self.event_list.itemconfig(0, foreground=core.MUTED)

    def add_event(self):
        title = self.event_title.get().strip()
        at = self.event_time.get().strip()
        if at == 'HH:MM':
            at = ''
        try:
            planner.add_event(self.base, title, self.selected_day.isoformat(), at)
        except ValueError:
            messagebox.showerror('التقويم', 'تحقق من اسم الموعد والوقت بصيغة HH:MM.',
                                 parent=self.win)
            return
        self.event_title.delete(0, 'end')
        self.event_time.delete(0, 'end')
        self.event_time.insert(0, 'HH:MM')
        self._draw_month()
        self.refresh_calendar()

    def delete_event(self):
        selected = self.event_list.curselection()
        if not selected or selected[0] >= len(self.event_rows):
            messagebox.showinfo('التقويم', 'اختر موعدًا من القائمة أولًا.', parent=self.win)
            return
        kind, item_id = self.event_rows[selected[0]]
        if kind != 'event':
            messagebox.showinfo('التقويم', 'المهمة تُدار من صفحة قائمة المهام.', parent=self.win)
            return
        planner.delete_event(self.base, item_id)
        self._draw_month()
        self.refresh_calendar()

    def refresh_rewards(self):
        if not hasattr(self, 'level_label'):
            return
        state = planner.load_rewards(self.base)
        level, progress = planner.level_progress(state['xp'])
        self.level_label.config(text='المستوى %d' % level)
        self.xp_label.config(text='%d / 100 نقطة للمستوى التالي   ·   بقي %d نقطة' %
                             (progress, 100 - progress))
        self.xp_bar.configure(value=progress)
        self.sessions_value.config(text=str(state['sessions']))
        self.minutes_value.config(text='%d' % state['study_minutes'])
        self.tasks_value.config(text=str(state['tasks_done']))
        self.total_value.config(text='%d XP' % state['xp'])

    def show(self):
        self.win.deiconify()
        self.win.lift()
        self.refresh_all()

    def close(self):
        try:
            self.pet.planner_window = None
        except Exception:
            pass
        self.win.destroy()
