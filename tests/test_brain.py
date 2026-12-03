# -*- coding: utf-8 -*-
"""اختبارات العقل والأوامر والإعدادات. شغّلها: python -m unittest discover tests"""
import os
import sys
import tempfile
import unittest
import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import brain
import secure


class TestText(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(brain.norm('أَهْلاً'), 'اهلا')
        self.assertEqual(brain.norm('مُذَاكَرَة'), 'مذاكره')
        self.assertEqual(brain.norm('١٢٣'), '123')

    def test_key(self):
        self.assertEqual(brain.key('Focus To-Do'), 'focustodo')


class TestCommands(unittest.TestCase):
    def p(self, text, custom=None):
        return brain.parse_command(text, custom)

    def kind(self, text):
        return self.p(text)['kind']

    def test_basic(self):
        self.assertEqual(self.kind(''), 'empty')
        self.assertEqual(self.kind('مساعدة'), 'help')
        self.assertEqual(self.kind('هلا'), 'greet')
        self.assertEqual(self.kind('شكرا'), 'thanks')
        self.assertEqual(self.kind('من انت'), 'identity')
        self.assertEqual(self.kind('hello'), 'greet')
        self.assertEqual(self.kind('كم الساعة'), 'time')
        self.assertEqual(self.kind('كم التاريخ'), 'date')

    def test_timer(self):
        i = self.p('مؤقت 25')
        self.assertEqual(i['kind'], 'timer_start')
        self.assertEqual(i['minutes'], 25)
        self.assertIsNone(self.p('مؤقت')['minutes'])
        self.assertEqual(self.p('مؤقت 45 في Focus To-Do')['focus_app'], True)
        self.assertEqual(self.kind('وقف المؤقت'), 'timer_stop')
        self.assertEqual(self.kind('كم باقي'), 'timer_remaining')
        i = self.p('استراحة 10')
        self.assertEqual(i['kind'], 'break_start')
        self.assertEqual(i['minutes'], 10)
        self.assertEqual(self.kind('ابدأ مذاكرة 30'), 'timer_start')
        self.assertEqual(self.p('مؤقت 300')['minutes'], 180)

    def test_stats_goal(self):
        self.assertEqual(self.kind('كم ذاكرت'), 'stats')
        self.assertEqual(self.kind('إحصائيات الأسبوع'), 'stats_week')
        i = self.p('هدف 120')
        self.assertEqual(i['kind'], 'goal_set')
        self.assertEqual(i['minutes'], 120)

    def test_remind(self):
        i = self.p('ذكرني بعد 10 دقائق أشرب ماء')
        self.assertEqual(i['kind'], 'remind')
        self.assertEqual(i['minutes'], 10)
        self.assertIn('ماء', i['text'])

    def test_open_close(self):
        self.assertEqual(self.p('افتح كروم')['name'], 'كروم')
        self.assertEqual(self.kind('شغل يوتيوب'), 'open')
        self.assertEqual(self.p('اغلق كروم')['kind'], 'close')
        self.assertEqual(self.p('سكر كروم')['kind'], 'close')
        self.assertEqual(self.p('سيب التطبيق كروم شغال'),
                         {'kind': 'allow_app', 'name': 'كروم'})
        self.assertEqual(self.p('سيب التطبيق الفلاني يتكركووو'),
                         {'kind': 'allow_app', 'name': 'الفلاني'})
        self.assertEqual(self.p('احظر التطبيق كروم'),
                         {'kind': 'block_app', 'name': 'كروم'})
        self.assertEqual(self.kind('افتح التنزيلات'), 'open')
        self.assertEqual(self.kind('افتح https://x.com'), 'open')

    def test_settings(self):
        self.assertEqual(self.kind('الإعدادات'), 'settings')
        self.assertEqual(self.kind('افتح الإعدادات'), 'settings')
        self.assertEqual(self.p('افتح إعدادات ويندوز')['kind'], 'open')

    def test_strict_commands(self):
        self.assertEqual(self.p('فعّل الوضع الصارم')['kind'], 'strict_mode')
        self.assertTrue(self.p('شغل الوضع الصارم')['on'])
        self.assertFalse(self.p('اطفي الوضع الصارم')['on'])
        self.assertEqual(self.kind('وش فاتح الحين؟'), 'active_window')
        self.assertEqual(self.kind('خطط لي'), 'study_plan')
        self.assertEqual(self.kind('حلل جلستي'), 'session_analysis')
        self.assertEqual(self.p('نام 5')['kind'], 'pet_sleep')
        self.assertEqual(self.p('نام 5')['minutes'], 5)

    def test_distraction_detection(self):
        settings = dict(brain.DEFAULT_SETTINGS)
        self.assertTrue(brain.is_distraction(settings, {
            'exe': 'chrome.exe', 'title': 'youtube - watch'}))
        self.assertFalse(brain.is_distraction(settings, {
            'exe': 'chrome.exe', 'title': 'دراسة الرياضيات - google docs'}))
        self.assertTrue(brain.is_distraction(settings, {
            'exe': 'spotify.exe', 'title': 'music'}))
        settings['allowed_exes'].append('spotify.exe')
        self.assertFalse(brain.is_distraction(settings, {
            'exe': 'spotify.exe', 'title': 'music'}))
        settings['strict_mode'] = False
        self.assertFalse(brain.is_distraction(settings, {
            'exe': 'spotify.exe', 'title': 'music'}))

    def test_fullscreen_game_detection(self):
        settings = brain.normalize_settings({})
        self.assertTrue(brain.is_fullscreen_game_process(settings, {
            'exe': 'RobloxPlayerBeta.exe'}))
        self.assertTrue(brain.is_fullscreen_game_process(settings, {
            'exe': 'MyGame-Win64-Shipping.exe'}))
        self.assertFalse(brain.is_fullscreen_game_process(settings, {
            'exe': 'chrome.exe'}))
        settings['fullscreen_game_exes'].append('customstudygame.exe')
        self.assertTrue(brain.is_fullscreen_game_process(settings, {
            'exe': 'customstudygame.exe'}))

    def test_device(self):
        self.assertEqual(self.kind('قفل الجهاز'), 'lock')
        self.assertEqual(self.kind('اطفي الجهاز'), 'shutdown')
        self.assertEqual(self.kind('الغ الإطفاء'), 'cancel_shutdown')
        self.assertEqual(self.kind('اعادة تشغيل الجهاز'), 'restart')
        self.assertEqual(self.kind('نيم الجهاز'), 'sleep')
        self.assertEqual(self.kind('اظهر سطح المكتب'), 'show_desktop')

    def test_media_volume(self):
        i = self.p('ارفع الصوت 20')
        self.assertEqual((i['kind'], i['dir'], i['n']), ('volume', 'up', 20))
        self.assertEqual(self.p('كتم الصوت')['dir'], 'mute')
        self.assertEqual(self.p('وقف الموسيقى')['kind'], 'media')
        self.assertEqual(self.p('الأغنية التالية')['what'], 'next')

    def test_misc(self):
        self.assertEqual(self.kind('لقطة شاشة'), 'screenshot')
        self.assertEqual(self.p('ابحث عن بايثون')['q'], 'بايثون')
        self.assertEqual(self.kind('اخرج'), 'quit')
        self.assertEqual(self.kind('اختف'), 'hide')
        i = self.p('وضع المذاكرة اطفي')
        self.assertEqual((i['kind'], i['on']), ('study_mode', False))
        self.assertEqual(self.kind('شيء غريب'), 'unknown')

    def test_custom(self):
        i = self.p('افتح برنامجي', {'برنامجي': 'C:\\x.exe'})
        self.assertEqual(i['kind'], 'custom')
        self.assertEqual(i['target'], 'C:\\x.exe')


class TestStats(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.base = self.tmp

    def test_add_and_read(self):
        brain.add_minutes(self.base, 25)
        brain.add_minutes(self.base, 10)
        self.assertEqual(brain.minutes_today(self.base), 35)
        self.assertEqual(brain.week_minutes(self.base), 35)
        self.assertTrue(os.path.exists(os.path.join(self.base, 'sessions.jsonl')))

    def test_week_shape(self):
        rows = brain.week_stats(self.base)
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][0].weekday(), 0)

    def test_settings_roundtrip(self):
        s = brain.load_settings(self.base)
        s['pomodoro_minutes'] = 40
        brain.save_settings(self.base, s)
        s2 = brain.load_settings(self.base)
        self.assertEqual(s2['pomodoro_minutes'], 40)
        self.assertIn('distract_exes', s2)

    def test_quiet_hours(self):
        s = {'quiet_hours': {'enabled': True, 'start': '23:00', 'end': '06:00'}}
        self.assertTrue(brain.in_quiet_hours(s, datetime.datetime(2026, 1, 1, 23, 30)))
        self.assertTrue(brain.in_quiet_hours(s, datetime.datetime(2026, 1, 1, 5, 59)))
        self.assertFalse(brain.in_quiet_hours(s, datetime.datetime(2026, 1, 1, 12, 0)))


class TestSecure(unittest.TestCase):
    def test_dpapi(self):
        if os.name != 'nt':
            self.skipTest('Windows only')
        enc = secure.protect('sk-test-123')
        self.assertTrue(enc and enc.startswith('dpapi:'))
        self.assertEqual(secure.unprotect(enc), 'sk-test-123')

    def test_plain_passthrough(self):
        self.assertEqual(secure.unprotect('sk-raw'), 'sk-raw')

    def test_save_key(self):
        s = {}
        secure.save_key(s, 'sk-abc')
        self.assertEqual(secure.get_key(s), 'sk-abc')
        self.assertTrue(secure.has_key(s))


if __name__ == '__main__':
    unittest.main()
