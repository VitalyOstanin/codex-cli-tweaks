"""Check the overload indicator rendered from a status-line snapshot."""

import json
from pathlib import Path
import subprocess
import unittest


FORMATTER = Path(__file__).with_name("statusline.sh")


def nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.get("children", []):
            yield from nodes(child)


def content(value):
    if isinstance(value, str):
        return value
    return "".join(map(content, value.get("children", [])))


class OverloadFooterTests(unittest.TestCase):
    def render(self, width, retry=None, *, goal=False, tasks=False):
        thread = {
            "name": "Release demo",
            "model": {"display_name": "GPT-5.4", "reasoning_level": "medium"},
        }
        if retry is not None:
            thread["overload_retry"] = retry
        if goal:
            thread["goal"] = {"status": "active", "objective": "Check the release fixtures. " * 8}
        if tasks:
            thread["task_progress"] = {"completed": 1, "total": 3}
        state = {
            "thread": thread,
            "app": {"width": width, "cli_version": "0.177.3", "statusline_actions": ["toggle_tasks"]},
            "config": {"statusline_items": ["thread-name", "task-progress", "model-with-reasoning", "codex-version"]},
        }
        result = subprocess.run(
            ["bash", str(FORMATTER)], input=json.dumps(state), capture_output=True,
            text=True, timeout=5, check=True,
        )
        return json.loads(result.stdout)

    def test_first_retry_is_red_and_precedes_empty_task_state(self):
        tree = self.render(134, {"attempt": 1, "max_attempts": 5})
        self.assertIn("Overloaded 1/5 No tasks", content(tree).splitlines()[-1])
        warning = next(node for node in nodes(tree) if "props" in node and content(node) == "Overloaded 1/5")
        self.assertEqual(warning["props"]["color"], "red")
        self.assertFalse(any("Overloaded" in content(node) for node in nodes(tree) if node["type"] == "action"))

    def test_second_retry_follows_goal_continuation_in_narrow_layout(self):
        tree = self.render(52, {"attempt": 2, "max_attempts": 5}, goal=True)
        lines = content(tree).splitlines()
        self.assertEqual(len(lines), 3)
        self.assertIn("Overloaded 2/5 No tasks", lines[-1])
        self.assertTrue(all(len(line) <= 52 for line in lines))

    def test_unknown_limit_and_nonempty_tasks(self):
        tree = self.render(134, {"attempt": 2}, tasks=True)
        self.assertIn("Overloaded 2 Tasks 1/3", content(tree).splitlines()[-1])

    def test_no_retry_state_hides_warning(self):
        for value in (None, {}, {"attempt": True}, {"attempt": 0}):
            with self.subTest(value=value):
                self.assertNotIn("Overloaded", content(self.render(134, value)))


if __name__ == "__main__":
    unittest.main()
