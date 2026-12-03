# -*- coding: utf-8 -*-
import copy
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import brain


class TestSettingsNormalization(unittest.TestCase):
    def test_defaults_roundtrip(self):
        settings = brain.normalize_settings({})
        self.assertEqual(settings, brain.DEFAULT_SETTINGS)

    def test_invalid_numbers_are_bounded(self):
        settings = brain.normalize_settings({
            'pomodoro_minutes': 0,
            'break_minutes': 999,
            'nag_cooldown_seconds': 1,
            'pet_scale': 99,
            'ai_temperature': -4,
        })
        self.assertEqual(settings['pomodoro_minutes'], 1)
        self.assertEqual(settings['break_minutes'], 60)
        self.assertEqual(settings['nag_cooldown_seconds'], 5)
        self.assertEqual(settings['pet_scale'], 1.8)
        self.assertEqual(settings['ai_temperature'], 0.1)

    def test_empty_lists_stay_empty(self):
        settings = brain.normalize_settings({
            'distract_exes': [],
            'distract_words': [],
            'allowed_exes': [],
        })
        self.assertEqual(settings['distract_exes'], [])
        self.assertEqual(settings['distract_words'], [])
        self.assertEqual(settings['allowed_exes'], [])

    def test_invalid_quiet_hours_fall_back(self):
        settings = brain.normalize_settings({
            'quiet_hours': {'enabled': True, 'start': '99:99', 'end': 'bad'},
        })
        self.assertEqual(settings['quiet_hours']['start'], '23:00')
        self.assertEqual(settings['quiet_hours']['end'], '06:00')

    def test_legacy_remote_settings_migrate_to_local(self):
        settings = brain.normalize_settings({
            'ai_provider': 'gemini',
            'ai_base_url': 'https://generativelanguage.googleapis.com/v1beta',
            'ai_model': 'gemini-2.5-flash',
            'ai_api_key': 'dpapi:something',
            'ai_temperature': 1.2,
        })
        self.assertEqual(settings['ai_provider'], 'local')
        self.assertEqual(settings['ai_base_url'], 'http://127.0.0.1:11434/v1')
        self.assertEqual(settings['ai_model'], 'qwen2.5:3b')
        self.assertEqual(settings['ai_engine'], 'auto')
        self.assertEqual(settings['ai_model_key'], 'qwen3.5-4b')
        self.assertEqual(settings['ai_temperature'], 0.5)

    def test_remote_endpoint_is_rejected(self):
        settings = brain.normalize_settings({'ai_base_url': 'https://api.openai.com/v1'})
        self.assertEqual(settings['ai_base_url'], 'http://127.0.0.1:11434/v1')

    def test_local_ai_fields_are_validated(self):
        settings = brain.normalize_settings({
            'ai_engine': 'cloud',
            'ai_model_key': 'gpt-huge',
            'ai_model_path': 'C:/models/x.txt',
            'ai_base_url': 'http://localhost:1234/v1/',
            'ai_model': 'my-local-model',
            'ai_temperature': 9,
        })
        self.assertEqual(settings['ai_engine'], 'auto')
        self.assertEqual(settings['ai_model_key'], 'qwen3.5-4b')
        self.assertEqual(settings['ai_model_path'], '')
        self.assertEqual(settings['ai_base_url'], 'http://localhost:1234/v1')
        self.assertEqual(settings['ai_model'], 'my-local-model')
        self.assertEqual(settings['ai_temperature'], 1.5)

    def test_string_booleans_are_parsed(self):
        settings = brain.normalize_settings({
            'strict_mode': 'false',
            'nag_enabled': 'true',
            'quiet_hours': {'enabled': 'false', 'start': '23:00', 'end': '06:00'},
        })
        self.assertFalse(settings['strict_mode'])
        self.assertTrue(settings['nag_enabled'])
        self.assertFalse(settings['quiet_hours']['enabled'])

    def test_corrupt_file_is_repaired(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'settings.json')
            with open(path, 'w', encoding='utf-8') as f:
                f.write('{broken json')
            settings = brain.load_settings(tmp)
            self.assertEqual(settings['pomodoro_minutes'], 25)
            self.assertTrue(os.path.exists(path))

    def test_save_normalizes_and_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = copy.deepcopy(brain.DEFAULT_SETTINGS)
            settings['pomodoro_minutes'] = 999
            settings['distract_words'] = [' YouTube ', 'youtube', '']
            brain.save_settings(tmp, settings)
            loaded = brain.load_settings(tmp)
            self.assertEqual(loaded['pomodoro_minutes'], 180)
            self.assertEqual(loaded['distract_words'], ['youtube'])


if __name__ == '__main__':
    unittest.main()
