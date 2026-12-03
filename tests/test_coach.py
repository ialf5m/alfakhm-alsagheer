# -*- coding: utf-8 -*-
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import coach


class TestCoach(unittest.TestCase):
    def test_plan_without_timer(self):
        text = coach.study_plan({'remaining_min': 0})
        self.assertIn('25 دقيقة', text)
        self.assertIn('استرجاع', text)

    def test_plan_with_timer(self):
        text = coach.study_plan({'remaining_min': 20})
        self.assertIn('20 دقيقة', text)
        self.assertIn('تطبيق', text)

    def test_distraction_response(self):
        text = coach.respond('كيف ذاكر؟', {
            'is_distraction': True,
            'active_title': 'youtube',
        })
        self.assertIn('youtube', text)
        self.assertIn('سكّر', text)

    def test_focus_response(self):
        text = coach.respond('كيف ذاكر؟', {
            'mode': 'focus',
            'remaining_min': 12,
            'is_distraction': False,
        })
        self.assertIn('12 دقيقة', text)

    def test_session_analysis(self):
        text = coach.session_analysis({
            'mode': 'focus',
            'today_min': 30,
            'daily_goal': 90,
            'distractions': 2,
            'active_title': 'ملخص الرياضيات',
        })
        self.assertIn('30 من 90', text)
        self.assertIn('مرات التشتيت في الجلسة: 2', text)


if __name__ == '__main__':
    unittest.main()
