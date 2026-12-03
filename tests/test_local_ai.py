# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import threading
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import local_ai


class TestLocalUrls(unittest.TestCase):
    def test_accepts_only_loopback(self):
        for url in ('http://127.0.0.1:11434/v1', 'http://localhost:1234/v1',
                    'http://[::1]:8080/v1', 'https://127.0.0.1/v1'):
            self.assertTrue(local_ai.is_local_url(url), url)
        for url in ('https://api.openai.com/v1', 'http://192.168.1.9:11434/v1',
                    'http://10.0.0.5/v1', 'ftp://127.0.0.1', '', None,
                    'https://generativelanguage.googleapis.com/v1beta'):
            self.assertFalse(local_ai.is_local_url(url), url)

    def test_engine_normalization(self):
        self.assertEqual(local_ai.normalize_engine('OLLAMA'), 'ollama')
        self.assertEqual(local_ai.normalize_engine('bundled'), 'bundled')
        self.assertEqual(local_ai.normalize_engine('cloud'), 'auto')


class TestLocalModels(unittest.TestCase):
    def test_custom_gguf_is_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'my.gguf')
            with open(path, 'wb') as f:
                f.write(b'gguf')
            self.assertEqual(local_ai.resolve_model({'ai_model_path': path}), path)

    def test_missing_model_returns_none(self):
        with mock.patch.object(local_ai, 'preset_path',
                               return_value=os.path.join('Z:/none', 'x.gguf')):
            self.assertIsNone(local_ai.resolve_model({'ai_model_key': 'qwen2.5-3b'}))

    def test_presets_point_to_local_files(self):
        for key, meta in local_ai.MODEL_PRESETS.items():
            self.assertTrue(meta['url'].startswith('https://huggingface.co/'), key)
            self.assertTrue(meta['file'].endswith('.gguf'), key)
            self.assertGreater(meta['size'], 100 * 1024 * 1024, key)

    def test_status_bundled_ready_when_files_exist(self):
        s = {'ai_engine': 'bundled', 'ai_model_key': 'qwen2.5-0.5b',
             'ai_model_path': 'C:/m/unique-status.gguf'}
        with mock.patch.object(local_ai, 'find_server_exe', return_value='C:/r/llama-server.exe'), \
             mock.patch.object(local_ai, 'resolve_model', return_value='C:/m/unique-status.gguf'), \
             mock.patch.object(local_ai, '_server_alive', return_value=False):
            st = local_ai.status(s, refresh=True)
        self.assertTrue(st['ready'])
        self.assertEqual(st['engine'], 'bundled')
        self.assertIn('جاهز', st['detail'])

    def test_auto_prefers_bundled_over_empty_ollama(self):
        s = {'ai_engine': 'auto', 'ai_model_key': 'qwen2.5-0.5b',
             'ai_model_path': '',
             'ai_base_url': 'http://127.0.0.1:9999/v1'}
        with mock.patch.object(local_ai, 'find_server_exe', return_value='C:/r/llama-server.exe'), \
             mock.patch.object(local_ai, 'resolve_model', return_value='C:/m/auto.gguf'), \
             mock.patch.object(local_ai, '_server_alive', return_value=False), \
             mock.patch.object(local_ai, '_model_ids', return_value=[]):
            st = local_ai.status(s, refresh=True)
        self.assertTrue(st['ready'])
        self.assertEqual(st['engine'], 'bundled')


class TestLocalChat(unittest.TestCase):
    def test_chat_parses_openai_response(self):
        reply = {'choices': [{'message': {'content': '  أهلاً بك  '}}]}
        with mock.patch.object(local_ai, '_start_bundled',
                               return_value=('http://127.0.0.1:8099/v1', None)), \
             mock.patch.object(local_ai, '_http_json', return_value=reply) as http:
            text, err = local_ai.chat(
                {'ai_engine': 'bundled', 'ai_temperature': 0.5},
                [{'role': 'user', 'content': 'سلام'}])
        self.assertEqual(text, 'أهلاً بك')
        self.assertIsNone(err)
        url, payload = http.call_args[0][0], http.call_args[0][1]
        self.assertTrue(url.endswith('/chat/completions'))
        self.assertEqual(payload['temperature'], 0.5)
        self.assertFalse(payload['stream'])
        self.assertEqual(payload['chat_template_kwargs'], {'enable_thinking': False})
        self.assertFalse(local_ai.is_local_url('https://api.openai.com/v1'))

    def test_chat_falls_back_to_offline_coach(self):
        with mock.patch.object(local_ai, '_model_ids', return_value=False):
            text, err = local_ai.chat(
                {'ai_engine': 'ollama'},
                [{'role': 'user', 'content': 'تعبان وما أقدر أذاكر'}],
                context={'mode': 'idle'})
        self.assertIsNone(err)
        self.assertTrue(text)
        self.assertIn('استراحة', text)

    def test_chat_uses_first_available_model_if_configured_missing(self):
        reply = {'choices': [{'message': {'content': 'تم'}}]}
        settings = {'ai_engine': 'server', 'ai_base_url': 'http://127.0.0.1:1234/v1',
                    'ai_model': 'not-installed'}
        with mock.patch.object(local_ai, '_model_ids', return_value=['real-model']), \
             mock.patch.object(local_ai, '_http_json', return_value=reply) as http:
            text, err = local_ai.chat(settings, [{'role': 'user', 'content': 'مرحبا'}])
        self.assertEqual(text, 'تم')
        self.assertIsNone(err)
        self.assertEqual(http.call_args[0][1]['model'], 'real-model')

    def test_chat_reports_error_without_context(self):
        with mock.patch.object(local_ai, '_model_ids', return_value=False):
            text, err = local_ai.chat({'ai_engine': 'ollama'},
                                      [{'role': 'user', 'content': 'سلام'}])
        self.assertIsNone(text)
        self.assertIn('غير جاهز', err)

    def test_test_helper_returns_error_when_not_ready(self):
        with mock.patch.object(local_ai, '_model_ids', return_value=False):
            text, err = local_ai.test({'ai_engine': 'server'})
        self.assertIsNone(text)
        self.assertTrue(err)


class TestDownloads(unittest.TestCase):
    def test_extract_blocks_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            zpath = os.path.join(tmp, 'a.zip')
            with zipfile.ZipFile(zpath, 'w') as zf:
                zf.writestr('../evil.txt', 'bad')
                zf.writestr('bin/ok.txt', 'good')
            target = os.path.join(tmp, 'out')
            local_ai._safe_extract(zpath, target)
            self.assertFalse(os.path.exists(os.path.join(tmp, 'evil.txt')))
            self.assertTrue(os.path.exists(os.path.join(target, 'bin', 'ok.txt')))

    def test_cancel_stops_download(self):
        class FakeResp:
            headers = {'Content-Length': '10'}

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return b'x' * 5

        cancel = threading.Event()
        cancel.set()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(local_ai.urllib.request, 'urlopen',
                                  return_value=FakeResp()):
            with self.assertRaises(local_ai.Cancelled):
                local_ai.download_file('https://huggingface.co/x', os.path.join(tmp, 'm.gguf'),
                                       cancel=cancel)
            self.assertFalse(os.path.exists(os.path.join(tmp, 'm.gguf')))

    def test_runtime_url_falls_back_when_api_fails(self):
        with mock.patch.object(local_ai, '_http_json', side_effect=OSError('offline')):
            url = local_ai._runtime_asset_url('cpu')
        self.assertTrue(url.endswith('bin-win-cpu-x64.zip'))

    def test_install_runs_both_phases(self):
        calls = []
        with mock.patch.object(local_ai, 'install_runtime',
                               return_value='C:/r/llama-server.exe') as rt, \
             mock.patch.object(local_ai, 'install_model',
                               return_value='C:/m/x.gguf') as im:
            exe, model = local_ai.install(
                {'ai_model_key': 'qwen2.5-1.5b'},
                progress=lambda *a: calls.append(a))
        self.assertEqual(exe, 'C:/r/llama-server.exe')
        self.assertEqual(model, 'C:/m/x.gguf')
        self.assertTrue(rt.called and im.called)
        phases = [c[0] for c in calls]
        self.assertIn('المحرك', phases)
        self.assertIn('الموديل', phases)

    def test_remote_server_url_is_never_used(self):
        base, _model = local_ai._engine_base_model(
            {'ai_base_url': 'https://api.openai.com/v1', 'ai_model': 'x'})
        self.assertTrue(local_ai.is_local_url(base))
        self.assertEqual(base, local_ai.DEFAULT_OLLAMA_BASE)


if __name__ == '__main__':
    unittest.main()
