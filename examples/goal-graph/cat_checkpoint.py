"""Publish a unified CAT branch to a paused native goal with a single trusted writer."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import uuid

from publish import publish


def checkpoint(home, node, helper, directory, workspace, thread, native, *, bind=False):
    for key in (thread, native):
        if str(uuid.UUID(key)) != key:
            raise ValueError("Expected canonical IDs")
    db = (home / "goals_1.sqlite").resolve(strict=True)
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        row = conn.execute("SELECT objective FROM thread_goals WHERE thread_id=? AND goal_id=? AND status='paused'",
                           (thread, native)).fetchone()
    if not row:
        raise ValueError("Pause the matching native goal first")
    objective, = row
    target = home / "goal-graph" / (thread + ".json")
    if target.exists():
        previous = json.loads(target.read_text())
        if previous["native"] == native and previous["group"] != "codex-goal-" + native:
            raise ValueError("Existing scheduler owns this binding")
    if not directory.is_absolute() or not directory.is_dir() or directory.stat().st_mode & 0o077:
        raise ValueError("Expected a private absolute journal directory")
    if not node.is_absolute() or not helper.is_absolute():
        raise ValueError("Expected absolute executable and adapter paths")

    def request(method):
        payload = dict(version=1, workspace=workspace, sessionID=thread, nativeId=native,
                       objective=objective, method=method)
        reply = subprocess.run([node, helper, directory, workspace, thread], env={}, cwd="/",
                               input=json.dumps(payload) + "\n", text=True, capture_output=True,
                               check=True, timeout=5)
        data = json.loads(reply.stdout)
        if data.get("version") != 1 or "error" in data or not isinstance(data.get("result"), dict):
            raise ValueError("Reconcile CAT binding before resuming")
        return data["result"]

    if bind and request("bind") != {"ok": True}:
        raise ValueError("Binding failed")
    plan = request("snapshot")
    if plan["goal"] != "codex-goal-" + native or plan["goal"] not in plan["members"]:
        raise ValueError("Unexpected branch")
    publish(home, thread, native, objective, plan, paused_only=True)
    if request("snapshot") != plan:
        raise ValueError("Journal changed during publication. Keep paused and refresh")
    return plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("home", "node", "helper", "directory"):
        parser.add_argument(name, type=Path)
    for name in ("workspace", "thread", "native"):
        parser.add_argument(name)
    parser.add_argument("--bind", action="store_true", help="Create or revise the binding to the current objective")
    info = checkpoint(**vars(parser.parse_args()))
    print(info["state"], info["revision"], info["selected"])
