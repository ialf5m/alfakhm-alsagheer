# -*- coding: utf-8 -*-
"""تدقيق عملي شامل للإعدادات مع عزل البيانات واستعادة التشغيل التلقائي."""
import json
import os
import sys
import tempfile
import time
from unittest import mock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import core
import brain
import local_ai
import ai
import winapi
import pet
from settings_window import SettingsWindow


def registry_snapshot():
    if os.name != 'nt':
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, winapi.RUN_KEY) as key:
            return winreg.QueryValueEx(key, winapi.RUN_NAME)
    except FileNotFoundError:
        return None


def registry_restore(snapshot):
    if os.name != 'nt':
        return
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, winapi.RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
        if snapshot is None:
            try:
                winreg.DeleteValue(key, winapi.RUN_NAME)
            except FileNotFoundError:
                pass
        else:
            value, value_type = snapshot
            winreg.SetValueEx(key, winapi.RUN_NAME, 0, value_type, value)


def set_text(widget, value):
    widget.delete(0, 'end')
    widget.insert(0, str(value))


def run():
    original_registry = registry_snapshot()
    original_paths = {name: getattr(core, name) for name in (
        'DATA_DIR', 'SETTINGS_PATH', 'STATS_PATH', 'SESSIONS_PATH',
        'HISTORY_PATH', 'ERROR_PATH', 'LOG_PATH')}
    temp = tempfile.TemporaryDirectory()
    core.DATA_DIR = temp.name
    core.SETTINGS_PATH = os.path.join(temp.name, 'settings.json')
    core.STATS_PATH = os.path.join(temp.name, 'stats.json')
    core.SESSIONS_PATH = os.path.join(temp.name, 'sessions.jsonl')
    core.HISTORY_PATH = os.path.join(temp.name, 'chat_history.json')
    core.ERROR_PATH = os.path.join(temp.name, 'error.log')
    core.LOG_PATH = core.ERROR_PATH

    p = None
    w = None
    try:
        p = pet.Pet()
        w = SettingsWindow(p)
        for tab in ('general', 'study', 'monitor', 'ai', 'about'):
            w.show_tab(tab)
        print('PASS tabs: general/study/monitor/ai/about')

        w.v_engine.set(w._engine_labels['bundled'])
        w._engine_changed()
        assert str(w.e_base.cget('state')) == 'disabled'
        w.v_engine.set(w._engine_labels['ollama'])
        w._engine_changed()
        assert str(w.e_base.cget('state')) == 'normal'
        assert str(w.e_path.cget('state')) == 'disabled'
        w.v_engine.set(w._engine_labels['auto'])
        w._engine_changed()
        print('PASS AI engine switch toggles local fields')

        p.reset_position()
        area = winapi.monitor_work_area(default=(0, 0, p.sw, p.sh))
        expected_x = area[0] + (area[2] - area[0] - p.PW) / 2
        assert abs(p.x - expected_x) < 2
        print('PASS reset position centers pet')

        set_text(w.e_pomo, 30)
        set_text(w.e_break, 7)
        set_text(w.e_long, 20)
        set_text(w.e_sessions, 3)
        set_text(w.e_goal, 120)
        set_text(w.e_wgoal, 600)
        set_text(w.e_cool, 5)
        set_text(w.e_qs, '22:30')
        set_text(w.e_qe, '07:15')
        w.v_startup.set(False)
        w.v_top.set(False)
        w.v_full.set(False)
        w.v_nag.set(False)
        w.v_sound.set(False)
        w.v_quiet.set(True)
        w.v_strict.set(False)
        w.v_monitor.set(False)
        w.v_scale.set(1.2)
        w.v_ai.set(True)
        w.v_engine.set(w._engine_labels['ollama'])
        w.v_temp.set(0.4)
        set_text(w.e_base, 'http://127.0.0.1:1234/v1')
        set_text(w.e_model, 'audit-model')
        w.t_distract.delete('1.0', 'end')
        w.t_distract.insert('1.0', 'audit.exe')
        w.t_allowed.delete('1.0', 'end')
        w.t_allowed.insert('1.0', 'study.exe')
        w.t_words.delete('1.0', 'end')
        w.t_words.insert('1.0', 'audit-distraction')
        w.save()
        assert w.status.cget('text').startswith('تم الحفظ'), w.status.cget('text')
        saved = json.loads(open(core.SETTINGS_PATH, encoding='utf-8').read())
        expected = {
            'pomodoro_minutes': 30, 'break_minutes': 7, 'long_break_minutes': 20,
            'sessions_before_long_break': 3, 'daily_goal_minutes': 120,
            'weekly_goal_minutes': 600, 'nag_cooldown_seconds': 5,
            'strict_mode': False, 'monitor_enabled': False,
            'always_on_top': False, 'hide_on_fullscreen': False,
            'nag_enabled': False, 'reminders_sound': False,
            'pet_scale': 1.2, 'ai_enabled': True, 'ai_provider': 'local',
            'ai_engine': 'ollama', 'ai_model': 'audit-model', 'ai_temperature': 0.4,
            'ai_base_url': 'http://127.0.0.1:1234/v1',
        }
        for key, value in expected.items():
            assert saved[key] == value, (key, saved[key], value)
        assert saved['quiet_hours'] == {'enabled': True, 'start': '22:30', 'end': '07:15'}
        assert saved['distract_exes'] == ['audit.exe']
        assert saved['allowed_exes'] == ['study.exe']
        assert saved['distract_words'] == ['audit-distraction']
        assert p.nag_on is False
        assert p.root.attributes('-topmost') == 0
        assert p.idle_h > 190
        print('PASS valid save persists every setting and applies runtime effects')

        before = open(core.SETTINGS_PATH, 'rb').read()
        set_text(w.e_pomo, 0)
        set_text(w.e_cool, 4)
        set_text(w.e_qs, '99:99')
        set_text(w.e_base, 'https://example.com/v1')
        w.save()
        assert not w.status.cget('text').startswith('تم الحفظ')
        assert open(core.SETTINGS_PATH, 'rb').read() == before
        print('PASS invalid values are rejected without writing')

        set_text(w.e_pomo, 44)
        w.hide()
        assert open(core.SETTINGS_PATH, 'rb').read() == before
        w.show()
        print('PASS cancel hides without saving')

        set_text(w.e_pomo, 30)
        set_text(w.e_cool, 5)
        set_text(w.e_qs, '22:30')
        set_text(w.e_base, 'http://127.0.0.1:1234/v1')
        w.v_startup.set(True)
        w.save()
        assert winapi.startup_enabled()
        w.v_startup.set(False)
        w.save()
        assert not winapi.startup_enabled()
        winapi.restore_startup('"stale-path.exe"')
        w.v_startup.set(True)
        w.save()
        assert winapi.startup_value() == winapi.startup_command()
        w.v_startup.set(False)
        w.save()
        print('PASS startup enable/disable and stale-path repair')

        w.v_startup.set(False)
        with mock.patch.object(brain, 'save_settings', return_value=False):
            w.v_startup.set(True)
            w.save()
        assert not winapi.startup_enabled()
        print('PASS failed settings save rolls back startup change')

        form = w._form_settings()
        assert form['ai_provider'] == 'local'
        assert form['ai_base_url'] == 'http://127.0.0.1:1234/v1'
        set_text(w.e_base, 'http://192.168.1.50:1234/v1')
        form = w._form_settings()
        assert form['ai_base_url'] == local_ai.DEFAULT_OLLAMA_BASE
        set_text(w.e_base, 'http://127.0.0.1:1234/v1')
        print('PASS AI stays local and rejects remote endpoints')

        p.S['ai_enabled'] = True
        with mock.patch.object(local_ai, 'ready', return_value=True), \
             mock.patch.object(local_ai, 'status', return_value={'engine': 'bundled',
                                                                 'ready': True,
                                                                 'detail': 'جاهز'}):
            assert p.ai_available()
            assert ai.provider_label(p.S)
        prompt = ai.system_prompt(p.S, p.coach_context())
        assert 'السياق' in prompt and 'النافذة الحالية' in prompt
        with mock.patch.object(local_ai, 'chat', return_value=(None, 'المحرك غير جاهز')):
            text, err = ai.test({'ai_enabled': True})
        assert text is None and err
        print('PASS AI availability, context prompt, and offline error')

        w.show_tab('monitor')
        w.lb_running.delete(0, 'end')
        w.lb_running.insert('end', 'audit.exe')
        w.lb_running.selection_set(0)
        w.t_distract.delete('1.0', 'end')
        w._add_running()
        assert 'audit.exe' in w.t_distract.get('1.0', 'end')
        assert isinstance(winapi.running_apps(force=True), list)
        print('PASS running-app list and add-to-distractors flow')

        with mock.patch.object(winapi, 'start_menu_items', return_value=[('focus to-do', 'FocusToDo.lnk')]), \
             mock.patch.object(winapi, 'store_apps', return_value=[]):
            w._check_focus()
        assert 'FocusToDo.lnk' in w.lbl_focus.cget('text')
        print('PASS Focus To-Do detection')

        p.S['hide_on_fullscreen'] = True
        with mock.patch.object(winapi, 'get_foreground', return_value={'pid': 999, 'hwnd': 1}), \
             mock.patch.object(winapi, 'is_fullscreen', return_value=True):
            p._check_fullscreen()
        assert p._fs_hidden and not p.root.winfo_viewable()
        p.S['hide_on_fullscreen'] = False
        p._check_fullscreen()
        assert not p._fs_hidden and p.root.winfo_viewable()
        print('PASS fullscreen hide/show setting')

        with mock.patch.object(winapi, 'beep') as beep, mock.patch.object(p, 'say'):
            p.S['reminders_sound'] = False
            p.nag(strict=True, fg={'title': 'audit', 'exe': 'audit.exe'})
            beep.assert_not_called()
            p.S['reminders_sound'] = True
            p.nag(strict=True, fg={'title': 'audit', 'exe': 'audit.exe'})
            beep.assert_called_once()
        print('PASS reminder sound toggle')

        w.hide()
        p.mode = 'focus'
        p.mode_end = time.time() + 600
        p.nag_on = True
        p.S['monitor_enabled'] = False
        p.S['strict_mode'] = True
        p.S['quiet_hours']['enabled'] = False
        p.snooze_until = 0
        p.last_nag = {}
        with mock.patch.object(winapi, 'get_foreground', return_value={
                'pid': 999, 'hwnd': 1, 'exe': 'audit.exe', 'title': 'audit'}), \
             mock.patch.object(p, 'say') as say:
            p.check_foreground()
            say.assert_not_called()
            p.S['monitor_enabled'] = True
            p.check_foreground()
            assert say.call_count == 1
            p.check_foreground()
            assert say.call_count == 1
            p.last_nag['audit.exe|'] = time.time() - 6
            p.check_foreground()
            assert say.call_count == 2
        print('PASS monitor toggle and strict cooldown')

        with mock.patch('settings_window.messagebox.askyesno', return_value=True), \
             mock.patch.object(p, 'open_settings'):
            w._reset()
        reset = json.loads(open(core.SETTINGS_PATH, encoding='utf-8').read())
        assert reset == brain.normalize_settings(brain.DEFAULT_SETTINGS)
        assert not winapi.startup_enabled()
        print('PASS restore defaults resets settings and startup')
        print('SETTINGS AUDIT OK')
    finally:
        if p is not None and not p._closing:
            p.shutdown()
        registry_restore(original_registry)
        for name, value in original_paths.items():
            setattr(core, name, value)
        temp.cleanup()


if __name__ == '__main__':
    run()
