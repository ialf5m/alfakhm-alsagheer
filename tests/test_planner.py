# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import planner


class TestPlanner(unittest.TestCase):
    def test_tasks_and_rewards_persist_and_award_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            task = planner.add_task(tmp, 'مراجعة العلوم', '2026-12-05')
            planner.set_task_done(tmp, task['id'], True)
            planner.set_task_done(tmp, task['id'], False)
            planner.set_task_done(tmp, task['id'], True)
            rewards = planner.load_rewards(tmp)
            self.assertEqual(rewards['xp'], 10)
            self.assertEqual(rewards['tasks_done'], 1)
            self.assertTrue(planner.delete_task(tmp, task['id']))
            self.assertEqual(planner.load_rewards(tmp)['xp'], 10)

    def test_study_session_points_and_level_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(planner.award_study_session(tmp, 'session-a', 25)[0])
            self.assertFalse(planner.award_study_session(tmp, 'session-a', 25)[0])
            rewards = planner.load_rewards(tmp)
            self.assertEqual((rewards['xp'], rewards['study_minutes'], rewards['sessions']),
                             (25, 25, 1))
            self.assertEqual(planner.level_progress(125), (2, 25))

    def test_calendar_events_validate_and_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            event = planner.add_event(tmp, 'اختبار الرياضيات', '2026-12-07', '09:30')
            self.assertEqual(planner.load_data(tmp)['events'][0]['id'], event['id'])
            with self.assertRaises(ValueError):
                planner.add_event(tmp, 'موعد غير صالح', 'اليوم')
            self.assertTrue(planner.delete_event(tmp, event['id']))


if __name__ == '__main__':
    unittest.main()
