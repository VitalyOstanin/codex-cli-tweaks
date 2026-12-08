"""Regression tests for the saved-reset footer's event-driven refresh."""

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "statusline_provider", Path(__file__).with_name("statusline-provider.py"),
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

STATE = {
    "thread": {"id": "sample-session"},
    "app": {"width": 160},
    "config": {"statusline_items": ["weekly-limit"]},
    "account": {"rate_limits": [{
        "limit_id": "codex",
        "secondary_limit": {"used_percent": 45, "window_minutes": 10080, "resets_at": 2000000000},
    }]},
}
AVAILABLE = {"availableCount": 1, "credits": [{"expiresAt": None}]}
SPENT = {"availableCount": 0, "credits": []}


class ResetRefreshTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        cache = directory.name
        environment = patch.dict(module.os.environ, {"CODEX_HOME": cache})
        environment.start()
        self.addCleanup(environment.stop)
        self.first = module.Provider(cache)
        self.second = module.Provider(cache)

    def signal(self, name):
        target = self.first.reset_generation_file
        staged = target.with_suffix(".pending")
        staged.write_text(name, encoding="ascii")
        staged.replace(target)

    def wait_for_query(self, provider):
        provider.reset_refresh.join(timeout=3)
        self.assertFalse(provider.reset_refresh.is_alive())

    def test_existing_footers_refresh_on_signal_before_timer(self):
        with patch.object(module, "read_reset_credits", return_value=AVAILABLE) as query:
            for provider in (self.first, self.second):
                provider.render(STATE)
                self.wait_for_query(provider)
                self.assertIn("Limit reset", str(provider.render(STATE)))
                self.assertGreater(provider.reset_sample[2] - time.monotonic(), 290)
            self.assertEqual(query.call_count, 2)
            query.return_value = SPENT
            self.signal("sample-generation")
            for provider in (self.first, self.second):
                tree = provider.render(STATE)
                self.assertIn("7d:", str(tree))
                self.assertNotIn("Limit reset", str(tree))
                self.wait_for_query(provider)
                self.assertNotIn("Limit reset", str(provider.render(STATE)))
            self.assertEqual(query.call_count, 4)

    def test_new_signal_discards_an_in_flight_response(self):
        entered = Event()
        release = Event()

        def read():
            entered.set()
            release.wait(timeout=3)
            return AVAILABLE

        with patch.object(module, "read_reset_credits", side_effect=read) as query:
            try:
                self.first.render(STATE)
                self.assertTrue(entered.wait(timeout=3))
                self.signal("sample-generation")
                self.assertNotIn("Limit reset", str(self.first.render(STATE)))
                self.assertEqual(query.call_count, 1)
            finally:
                release.set()
                self.wait_for_query(self.first)

        with patch.object(module, "read_reset_credits", return_value=SPENT) as query:
            self.assertNotIn("Limit reset", str(self.first.render(STATE)))
            self.wait_for_query(self.first)
            self.assertNotIn("Limit reset", str(self.first.render(STATE)))
            self.assertEqual(query.call_count, 1)

    def test_signal_is_scoped_to_codex_home(self):
        with TemporaryDirectory() as other_home:
            with patch.dict(module.os.environ, {"CODEX_HOME": other_home}):
                other = module.Provider(other_home)
            with patch.object(module, "read_reset_credits", return_value=AVAILABLE) as query:
                self.first.render(STATE)
                other.render(STATE)
                self.wait_for_query(self.first)
                self.wait_for_query(other)

                self.signal("sample-generation")
                query.return_value = SPENT
                self.assertIn("Limit reset", str(other.render(STATE)))
                self.assertEqual(query.call_count, 2)
                self.assertNotIn("Limit reset", str(self.first.render(STATE)))
                self.wait_for_query(self.first)
                self.assertEqual(query.call_count, 3)

    def test_timer_remains_available(self):
        with patch.object(module, "read_reset_credits", return_value=AVAILABLE) as query:
            self.first.render(STATE)
            self.wait_for_query(self.first)
            self.assertIn("Limit reset", str(self.first.render(STATE)))
            generation, summary, _ = self.first.reset_sample
            self.first.reset_sample = (generation, summary, time.monotonic() - 1)
            query.return_value = SPENT
            self.first.render(STATE)
            self.wait_for_query(self.first)
            self.assertNotIn("Limit reset", str(self.first.render(STATE)))
            self.assertEqual(query.call_count, 2)


if __name__ == "__main__":
    unittest.main()
