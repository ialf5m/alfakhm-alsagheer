# -*- coding: utf-8 -*-
"""نافذة المهام والتقويم والمكافآت."""
import calendar
import datetime
import os
import tkinter as tk
from tkinter import messagebox

import core
import brain
import planner


class PlannerWindow:
    def __init__(self, pet):
        self.pet = pet
        self.base = core.DATA_DIR
        self.month = datetime.date.today().replace(day=1)
        self.selected_day = datetime.date.today()
        self.current_page = 'tasks'
        self.logo = None

        self.win = tk.Toplevel(pet.root)
        self.win.title('المهام والتقويم — ' + core.APP_NAME)
        self.win.configure(bg=core.BG)
        self.win.geometry('820x650')
        self.win.minsize(680, 560)
        self.win.attributes('-topmost', True)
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

    def _button(self, parent, text, command, primary=False):
        return tk.Button(parent, text=text, command=command,
                         bg=core.GREEN if primary else core.BG3,
                         fg='#05140b' if primary else core.GREEN_L,
                         activebackground=core.GREEN_L if primary else core.GREEN_D,
                         activeforeground='#05140b' if primary else 'white',
                         relief='flat', bd=0, padx=12, pady=7,
                         font=(core.FONT, 10, 'bold'), cursor='hand2')

    def _build_header(self):
        head = tk.Frame(self.win, bg=core.BG2)
        head.pack(fill='x', padx=14, pady=(14, 10))
        brand = tk.Frame(head, bg=core.BG2)
        brand.pack(side='right', fill='x', expand=True, padx=14, pady=12)
        tk.Label(brand, text='مخططي الدراسي', bg=core.BG2, fg=core.GREEN_L,
                 font=(core.FONT, 18, 'bold'), anchor='e').pack(fill='x')
        tk.Label(brand, text='رتّب يومك، تابع تقدمك، واجمع نقاطًا مع كل إنجاز',
                 bg=core.BG2, fg=core.MUTED, font=(core.FONT, 10),
                 anchor='e').pack(fill='x', pady=(3, 0))
        try:
            from PIL import Image, ImageTk
            image = Image.open(os.path.join(core.ASSETS, 'alf5m-logo.png')).convert('RGBA')
            image.thumbnail((112, 64), Image.Resampling.LANCZOS)
            self.logo = ImageTk.PhotoImage(image)
            tk.Label(head, image=self.logo, bg=core.BG2).pack(side='left', padx=14)
        except Exception:
            pass

    def _build_nav(self):
        self.nav = tk.Frame(self.win, bg=core.BG)
        self.nav.pack(fill='x', padx=14, pady=(0, 9))
        self.nav_buttons = {}
        for key, label in (('tasks', 'قائمة المهام'), ('calendar', 'التقويم'),
                           ('rewards', 'المكافآت والمستوى')):
            b = self._button(self.nav, label, lambda k=key: self.show_page(k))
            b.pack(side='right', padx=(0, 6))
            self.nav_buttons[key] = b

    def _page(self, key):
        page = tk.Frame(self.win, bg=core.BG)
        self.pages[key] = page
        return page

    def _build_tasks(self):
        page = self._page('tasks')
        add = tk.Frame(page, bg=core.BG2)
        add.pack(fill='x', padx=4, pady=(3, 10))
        self.task_title = tk.Entry(add, bg=core.BG, fg=core.TXT,
                                   insertbackground=core.GREEN_L, bd=0,
                                   justify='right', font=(core.FONT, 11),
                                   highlightthickness=1, highlightbackground=core.BORDER)
        self.task_title.pack(side='right', fill='x', expand=True, padx=8, pady=9, ipady=7)
        self.task_title.insert(0, 'اكتب مهمة جديدة...')
        self.task_title.bind('<FocusIn>', lambda _e: self._clear_placeholder(self.task_title,
                                                                             'اكتب مهمة جديدة...'))
        self.task_due = tk.Entry(add, width=13, bg=core.BG, fg=core.MUTED,
                                 insertbackground=core.GREEN_L, bd=0, justify='center',
                                 font=(core.FONT, 10), highlightthickness=1,
                                 highlightbackground=core.BORDER)
        self.task_due.pack(side='right', padx=(0, 8), pady=9, ipady=8)
        self.task_due.insert(0, 'YYYY-MM-DD')
        self.task_due.bind('<FocusIn>', lambda _e: self._clear_placeholder(self.task_due,
                                                                           'YYYY-MM-DD'))
        self._button(add, 'إضافة', self.add_task, primary=True).pack(side='left', padx=8, pady=8)

        tk.Label(page, text='مهامي', bg=core.BG, fg=core.TXT,
                 font=(core.FONT, 13, 'bold'), anchor='e').pack(fill='x', padx=5, pady=(0, 6))
        frame = tk.Frame(page, bg=core.BG2)
        frame.pack(fill='both', expand=True, padx=4)
        scroll = tk.Scrollbar(frame)
        scroll.pack(side='left', fill='y')
        self.task_list = tk.Listbox(frame, bg=core.BG2, fg=core.TXT,
                                    selectbackground=core.GREEN_D, selectforeground='white',
                                    relief='flat', bd=0, activestyle='none',
                                    font=(core.FONT, 11), justify='right',
                                    yscrollcommand=scroll.set, height=14)
        self.task_list.pack(side='right', fill='both', expand=True, padx=8, pady=8)
        scroll.config(command=self.task_list.yview)
        buttons = tk.Frame(page, bg=core.BG)
        buttons.pack(fill='x', padx=4, pady=9)
        self._button(buttons, 'حذف المهمة', self.delete_task).pack(side='left')
        self._button(buttons, 'إنجاز / تراجع', self.toggle_task, primary=True).pack(side='right')
        self.task_ids = []
        self.refresh_tasks()

    def _build_calendar(self):
        page = self._page('calendar')
        top = tk.Frame(page, bg=core.BG)
        top.pack(fill='x', padx=4, pady=(3, 9))
        self._button(top, 'الشهر التالي  ›', lambda: self.shift_month(1)).pack(side='left')
        self.month_label = tk.Label(top, bg=core.BG, fg=core.GREEN_L,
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
        self.selected_label.pack(fill='x', padx=12, pady=(10, 4))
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
        self.event_list = tk.Listbox(section, bg=core.BG2, fg=core.TXT,
                                     selectbackground=core.GREEN_D, relief='flat', bd=0,
                                     activestyle='none', font=(core.FONT, 10),
                                     justify='right', height=5)
        self.event_list.pack(fill='both', expand=True, padx=12, pady=(4, 6))
        actions = tk.Frame(section, bg=core.BG2)
        actions.pack(fill='x', padx=12, pady=(0, 8))
        self._button(actions, 'حذف الموعد المحدد', self.delete_event).pack(side='left')
        self.refresh_calendar()

    def _build_rewards(self):
        page = self._page('rewards')
        card = tk.Frame(page, bg=core.BG2)
        card.pack(fill='x', padx=4, pady=(4, 12))
        self.level_label = tk.Label(card, bg=core.BG2, fg=core.GREEN_L,
                                    font=(core.FONT, 22, 'bold'))
        self.level_label.pack(anchor='e', padx=20, pady=(20, 5))
        self.xp_label = tk.Label(card, bg=core.BG2, fg=core.TXT,
                                 font=(core.FONT, 12), anchor='e')
        self.xp_label.pack(fill='x', padx=20, pady=4)
        self.xp_bar = tk.Canvas(card, height=19, bg=core.BG3,
                                highlightthickness=0, bd=0)
        self.xp_bar.pack(fill='x', padx=20, pady=(6, 20))
        self.xp_bar.bind('<Configure>', lambda _e: self.refresh_rewards())

        self.reward_summary = tk.Label(page, bg=core.BG, fg=core.TXT,
                                       font=(core.FONT, 12), justify='right',
                                       anchor='ne', text='')
        self.reward_summary.pack(fill='x', padx=12, pady=12)
        tk.Label(page, text='كل دقيقة في جلسة مكتملة تمنحك نقطة، وإنجاز المهمة يمنحك 10 نقاط.',
                 bg=core.BG, fg=core.MUTED, font=(core.FONT, 10),
                 justify='right', anchor='e', wraplength=720).pack(fill='x', padx=12)
        self.refresh_rewards()

    def _clear_placeholder(self, entry, placeholder):
        if entry.get() == placeholder:
            entry.delete(0, 'end')
            entry.config(fg=core.TXT)

    def show_page(self, page):
        self.current_page = page
        for frame in self.pages.values():
            frame.pack_forget()
        self.pages[page].pack(fill='both', expand=True, padx=14, pady=(0, 12))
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
        self.task_list.delete(0, 'end')
        self.task_ids = []
        tasks = planner.load_data(self.base)['tasks']
        tasks.sort(key=lambda x: (bool(x.get('done')), x.get('due') or '9999-99-99',
                                  x.get('created') or ''))
        for task in tasks:
            due = ('  ·  ' + task['due']) if task.get('due') else ''
            mark = '✓' if task.get('done') else '○'
            self.task_list.insert('end', '%s  %s%s' % (mark, task.get('title', ''), due))
            self.task_ids.append(task['id'])

    def add_task(self):
        title = self.task_title.get().strip()
        due = self.task_due.get().strip()
        if due == 'YYYY-MM-DD':
            due = ''
        try:
            planner.add_task(self.base, title, due)
        except ValueError as exc:
            messagebox.showerror('المهمة', str(exc), parent=self.win)
            return
        self.task_title.delete(0, 'end')
        self.task_due.delete(0, 'end')
        self.task_due.insert(0, 'YYYY-MM-DD')
        self.refresh_tasks()
        self.refresh_calendar()

    def _selected_task(self):
        selected = self.task_list.curselection()
        return self.task_ids[selected[0]] if selected and selected[0] < len(self.task_ids) else None

    def toggle_task(self):
        task_id = self._selected_task()
        if not task_id:
            messagebox.showinfo('المهمة', 'اختر مهمة من القائمة أولًا.', parent=self.win)
            return
        data = planner.load_data(self.base)
        task = next((x for x in data['tasks'] if x['id'] == task_id), None)
        if not task:
            return
        was_done = bool(task.get('done'))
        planner.set_task_done(self.base, task_id, not was_done)
        if not was_done:
            self.pet.say('أحسنت! أنجزت مهمة وجمعت 10 نقاط.', 'laugh', timeout=4)
        self.refresh_all()

    def delete_task(self):
        task_id = self._selected_task()
        if not task_id:
            messagebox.showinfo('المهمة', 'اختر مهمة من القائمة أولًا.', parent=self.win)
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
                              relief='flat', bd=0, font=(core.FONT, 10), height=2,
                              cursor='hand2')
                b.grid(row=row, column=col, sticky='nsew', padx=2, pady=2)
                self.days.grid_rowconfigure(row, weight=1)

    def select_day(self, day):
        self.selected_day = day
        self._draw_month()
        self.refresh_calendar()

    def refresh_calendar(self):
        if not hasattr(self, 'event_list'):
            return
        self.selected_label.config(text='مواعيد ومهام يوم %s' % self.selected_day.strftime('%Y-%m-%d'))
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

    def add_event(self):
        title = self.event_title.get().strip()
        at = self.event_time.get().strip()
        if at == 'HH:MM':
            at = ''
        try:
            planner.add_event(self.base, title, self.selected_day.isoformat(), at)
        except ValueError as exc:
            messagebox.showerror('التقويم', str(exc) or 'تحقق من اسم الموعد والوقت بصيغة HH:MM.',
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
        self.xp_label.config(text='%d / 100 نقطة للمستوى التالي    •    إجمالي النقاط: %d' %
                             (progress, state['xp']))
        self.xp_bar.delete('all')
        width = max(1, self.xp_bar.winfo_width())
        self.xp_bar.create_rectangle(0, 0, width, 19, fill=core.BG3, outline='')
        self.xp_bar.create_rectangle(0, 0, width * progress / 100.0, 19,
                                     fill=core.GREEN, outline='')
        stats = brain_minutes(self.base)
        self.reward_summary.config(text=(
            '📚 جلسات مذاكرة مكتملة: %d\n'
            '⏱ وقت مذاكرة محتسب للمكافآت: %d دقيقة\n'
            '✅ مهام أنجزتها: %d\n'
            '📈 وقت التركيز المسجل في التطبيق: %d دقيقة'
        ) % (state['sessions'], state['study_minutes'], state['tasks_done'], stats))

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


def brain_minutes(base):
    data = brain.load_json(os.path.join(base, 'stats.json'), {})
    if not isinstance(data, dict):
        return 0
    return sum(max(0, int(value or 0)) for value in data.values()
               if isinstance(value, (int, float)))
