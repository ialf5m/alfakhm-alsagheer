# -*- coding: utf-8 -*-
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ai


class TestAILocal(unittest.TestCase):
    def test_provider_is_local(self):
        self.assertEqual(ai.provider({}), 'local')
        self.assertEqual(ai.provider({'ai_provider': 'gemini'}), 'local')

    def test_system_prompt_contains_session_context(self):
        prompt = ai.system_prompt({'strict_mode': True, 'daily_goal_minutes': 90}, {
            'mode': 'focus', 'remaining_min': 12, 'today': 30,
            'active_title': 'YouTube', 'distractions': 2,
            'is_distraction': True,
        })
        self.assertIn('صارم', prompt)
        self.assertIn('السياق', prompt)
        self.assertIn('YouTube', prompt)
        self.assertIn('12', prompt)

    def test_system_prompt_omits_window_when_not_distracting(self):
        prompt = ai.system_prompt({'strict_mode': False}, {
            'active_title': 'Google Chrome', 'distractions': 0,
            'is_distraction': False,
        })
        self.assertNotIn('Google Chrome', prompt)
        self.assertIn('لا يوجد تشتيت حالي', prompt)

    def test_history_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'chat_history.json')
            h = ai.History(path)
            h.add('user', 'سلام')
            h.add('assistant', 'هلا')
            again = ai.History(path)
            self.assertEqual([m['content'] for m in again.messages], ['سلام', 'هلا'])
            payload = again.payload({'strict_mode': False}, {'mode': 'idle'})
            self.assertEqual(payload[0]['role'], 'system')
            self.assertEqual(payload[-1]['role'], 'assistant')
            again.clear()
            with open(path, encoding='utf-8') as f:
                self.assertEqual(json.load(f), [])

    def test_history_has_no_message_count_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'chat_history.json')
            history = ai.History(path)
            for i in range(40):
                history.add('user' if i % 2 == 0 else 'assistant', 'رسالة %d' % i)
            loaded = ai.History(path)
            self.assertEqual(len(loaded.messages), 40)
            payload = loaded.payload({'ai_model_key': 'qwen2.5-3b'}, {})
            self.assertEqual(len(payload), 41)
            self.assertEqual(payload[-1]['content'], 'رسالة 39')

    def test_chat_delegates_to_local_engine_with_context(self):
        from unittest import mock
        ctx = {'mode': 'focus'}
        with mock.patch.object(ai.local_ai, 'chat',
                               return_value=('رد محلي', None)) as m:
            text, err = ai.chat({'ai_enabled': True},
                                [{'role': 'user', 'content': 'وش أذاكر؟'}],
                                context=ctx)
        self.assertEqual(text, 'رد محلي')
        self.assertIsNone(err)
        self.assertEqual(m.call_args.kwargs['context'], ctx)


if __name__ == '__main__':
    unittest.main()
