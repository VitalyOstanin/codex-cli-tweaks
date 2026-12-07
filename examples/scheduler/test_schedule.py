import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import uuid

import schedule


class ScheduleTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.thread = str(uuid.uuid4())
        self.job = {
            "thread": self.thread, "prompt": "report", "enabled": True,
            "calendar": "*-*-* *:00,30:00", "timezone": "Etc/UTC",
        }
        cfg = self.root / "jobs.toml"
        cfg.write_text('codex = "/bin/true"\nwebsocat = "/bin/true"\n[jobs]\n')
        self.scheduler = schedule.Scheduler(cfg, self.root / "state", self.root / "units")
        self.rollout = self.root / "rollout.jsonl"
        self.rollout.touch()
        self.run = {
            "id": str(uuid.uuid4()), "job": "one", "thread": self.thread,
            "rollout": str(self.rollout), "offset": 0, "inode": self.rollout.stat().st_ino,
            "socket": str(self.root / "server.sock"), "resume_attempts": 1,
            "marker": "[codex-schedule:one:test-run]", "admitted": time.time(),
        }
        self.lease = {"expires": time.time() + 100, "thread": self.thread}

    def append(self, kind, **payload):
        with self.rollout.open("a") as file:
            file.write(json.dumps({"type": kind, "payload": payload}) + "\n")

    def user(self, turn):
        self.append("response_item", type="message", role="user",
                    internal_chat_message_metadata_passthrough={"turn_id": turn},
                    content=[{"text": self.run["marker"] + "\nreport"}])

    def test_calendar_rate_and_duration(self):
        job = schedule.parse_job(self.job)
        self.assertEqual(job["duration_hours"], 48)
        self.assertTrue(job["calendar"].endswith("Etc/UTC"))
        for calendar in ("*-*-* *:00/2:00", "*-*-* *:00,02,15,58:00"):
            self.assertTrue(schedule.parse_job(self.job | {"calendar": calendar})["calendar"].startswith(calendar))
        for override in [
            {"duration_hours": 49}, {"calendar": "*-*-* *:00/1:00"},
            {"calendar": "*-*-* *:00,01:00"}, {"calendar": "*-*-* *:00,59:00"},
            {"calendar": "*-*-* *:00/0:00"}, {"calendar": "*-*-* *:00/59:00"},
            {"calendar": "*-*-* *:00:*"}, {"socket": "ws://localhost/rpc"},
            {"calendar": "daily\nOnBootSec=0"},
        ]:
            with self.subTest(override=override), self.assertRaises(schedule.ScheduleError):
                schedule.parse_job(self.job | override)

    def test_response_must_match_submitted_turn(self):
        self.user("ours")
        self.append("event_msg", type="task_complete", turn_id="other", last_agent_message="ignore")
        self.assertEqual(schedule.observe(self.run), {"status": "started", "turn": "ours"})
        self.append("event_msg", type="task_complete", turn_id="ours", last_agent_message="verified")
        self.assertEqual(schedule.observe(self.run), {"status": "answered", "turn": "ours"})

    def test_interrupted_turn_is_not_an_answer(self):
        self.user("ours")
        self.append("event_msg", type="turn_aborted", turn_id="ours")
        self.assertEqual(schedule.observe(self.run)["status"], "ended_without_answer")

    def test_incomplete_json_line_is_ignored(self):
        self.user("ours")
        with self.rollout.open("a") as file:
            file.write('{"type":')
        self.assertEqual(schedule.observe(self.run)["status"], "started")

    @patch("schedule.subprocess.run")
    def test_queued_resume_refusal_is_distinct_from_answer(self, subprocess_run):
        submission = str(uuid.uuid4())
        subprocess_run.return_value = Mock(
            returncode=0, stdout=f"Queued message {submission} for thread {self.thread}.\n",
            stderr=f"Warning: message was queued, but could not resume thread {self.thread}: already has an active writer",
        )
        self.scheduler.queue(self.job, self.run)
        self.assertEqual(self.run["status"], "queued_resume_refused")
        self.assertEqual(self.run["submission"], submission)
        self.assertEqual(self.run["reason"], "active_writer")

    @patch("schedule.subprocess.run")
    def test_pending_or_ambiguous_never_sends_duplicate(self, subprocess_run):
        self.scheduler.save(self.run, "uncertain")
        with patch.object(self.scheduler, "monitor", return_value=2) as monitor:
            self.assertEqual(self.scheduler.run_locked("one", self.job, self.lease,
                                                      self.scheduler.run_path(self.thread)), 2)
            monitor.assert_called_once()
            self.assertEqual(self.scheduler.run_locked("two", self.job, self.lease,
                                                      self.scheduler.run_path(self.thread)), 0)
        subprocess_run.assert_not_called()

    def test_second_job_can_admit_at_two_minutes(self):
        self.scheduler.home = self.root
        rollout = self.root / "sessions" / f"rollout-{self.thread}.jsonl"
        rollout.parent.mkdir()
        rollout.touch()
        self.job["socket"] = self.root / "server.sock"
        self.run["admitted"] = 1000
        self.lease["expires"] = 2000
        self.scheduler.save(self.run, "answered")
        schedule.write_json(self.scheduler.lease_path("two"), self.lease)
        path = self.scheduler.run_path(self.thread)
        with patch.object(self.scheduler, "app") as app, \
                patch.object(self.scheduler, "queue") as enqueue, \
                patch.object(self.scheduler, "monitor", return_value=0):
            app.return_value.thread.return_value = {"id": self.thread, "path": str(rollout)}
            with patch("schedule.time.time", return_value=1119):
                self.assertEqual(self.scheduler.run_locked("two", self.job, self.lease, path), 0)
            enqueue.assert_not_called()
            app.assert_not_called()
            with patch("schedule.time.time", return_value=1120):
                self.assertEqual(self.scheduler.run_locked("two", self.job, self.lease, path), 0)
            enqueue.assert_called_once()
            self.assertEqual(schedule.read_json(path)["admitted"], 1120)

    def test_withdraw_targets_only_verified_submission(self):
        self.scheduler.save(self.run, "uncertain")
        with patch.object(self.scheduler, "app") as app:
            app.return_value.queued_id.return_value = "exact-submission"
            app.return_value.request.return_value = {"deleted": True}
            self.scheduler.withdraw(self.run)
            app.return_value.request.assert_called_once_with("thread/queue/delete", {
                "threadId": self.thread, "queuedSubmissionId": "exact-submission",
            })
        self.assertEqual(self.run["status"], "withdrawn")

    def test_recovery_reuses_entry_and_limits_resume_attempts(self):
        self.scheduler.save(self.run, "queued_resume_refused")
        clock = [0]

        def advance(seconds):
            clock[0] += seconds

        with patch.object(self.scheduler, "app") as app, \
                patch("schedule.time.monotonic", side_effect=lambda: clock[0]), \
                patch("schedule.time.sleep", side_effect=advance), \
                patch.object(self.scheduler, "queue") as enqueue:
            server = app.return_value
            server.queued_id.return_value = "exact-submission"
            server.thread.return_value = {"status": {"type": "notLoaded"}}
            result = self.scheduler.monitor(self.run, self.lease["expires"])
            self.assertEqual(result, 2)
            self.assertEqual(server.request.call_count, 2)
            server.request.assert_called_with("thread/resume", {
                "threadId": self.thread, "excludeTurns": True,
            })
            self.assertEqual(self.run["resume_attempts"], 3)
            enqueue.assert_not_called()

    def test_disabled_lease_never_enters_worker(self):
        schedule.write_json(self.scheduler.lease_path("one"), self.lease | {"disabled": True})
        with patch.object(self.scheduler, "run_locked") as worker:
            self.assertEqual(self.scheduler.run("one", self.job), 0)
            worker.assert_not_called()

    @patch("schedule.systemctl")
    @patch("schedule.subprocess.run")
    def test_timer_is_nonpersistent_and_renew_requires_command(self, _run, _systemctl):
        job = schedule.parse_job(self.job)
        self.scheduler.enable("one", job, renew=False)
        timer = self.scheduler.units / "codex-schedule-one.timer"
        content = timer.read_text()
        self.assertIn("Persistent=false", content)
        self.assertIn("WantedBy=timers.target", content)
        lease = schedule.read_json(self.scheduler.lease_path("one"))
        self.scheduler.enable("one", job, renew=False)
        self.assertEqual(lease, schedule.read_json(self.scheduler.lease_path("one")))
        self.assertEqual(os.stat(timer).st_mode & 0o777, 0o644)
