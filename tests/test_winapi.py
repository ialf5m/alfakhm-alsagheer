# -*- coding: utf-8 -*-
"""Focused Windows API tests that mock process termination."""
import os
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import winapi


class TestProcessTermination(unittest.TestCase):
    @patch('winapi.IS_WIN', True)
    @patch('winapi.subprocess.run')
    def test_terminate_one_process_tree(self, run):
        run.return_value = types.SimpleNamespace(returncode=0, stdout=b'closed', stderr=b'')
        self.assertEqual(winapi.terminate_process(12345), (True, 'closed'))
        run.assert_called_once_with(
            ['taskkill', '/PID', '12345', '/F', '/T'],
            capture_output=True, creationflags=winapi.NO_WINDOW, timeout=10)

    def test_invalid_pid_is_ignored(self):
        with patch('winapi.IS_WIN', True), patch('winapi.subprocess.run') as run:
            self.assertEqual(winapi.terminate_process(0), (False, 'invalid process id'))
            run.assert_not_called()

    @patch('winapi.IS_WIN', True)
    @patch('winapi.user32.PostMessageW', return_value=1)
    def test_close_window_targets_one_window(self, post_message):
        self.assertEqual(winapi.close_window(456), (True, ''))
        post_message.assert_called_once_with(456, 0x0010, 0, 0)


if __name__ == '__main__':
    unittest.main()
