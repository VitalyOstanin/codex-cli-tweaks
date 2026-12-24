"""Publish an explicit, time-limited checkpoint to the local goal extension."""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
from contextlib import closing
import tempfile
import time
import uuid


def resolve_binding(home, thread, anchor, native=None):
    """Pin the first matching objective. Validate the original identity on later saves."""
    def ensure(ok, message):
        if not ok:
            raise ValueError(message)

    db = (home / "goals_1.sqlite").resolve(strict=True)
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn, conn:
        row = conn.execute("SELECT goal_id,objective FROM thread_goals WHERE thread_id=?", (thread,)).fetchone()
    ensure(row, "no native goal")
    binding = dict(thread=thread, native=row[0], objective=row[1])
    if native is None and "nativeBinding" not in anchor:
        ensure(anchor.get("nativeObjective") == row[1] and row[1].strip(),
                "set nativeObjective to the exact current objective")
        native = row[0]
    if "nativeObjective" in anchor:
        ensure(anchor["nativeObjective"] == row[1], "objective changed")
    if native:
        ensure(native == row[0], "wrong goal")
        ensure(anchor.get("nativeBinding", binding) == binding, "do not rebind silently")
    else:
        ensure(anchor.get("nativeBinding") == binding, "verify session, goal and objective before binding")
    return binding


def publish(home, thread, native, expected, plan, *, paused_only=False):
    if str(uuid.UUID(thread)) != thread or str(uuid.UUID(native)) != native:
        raise ValueError("use canonical IDs")
    db = (home / "goals_1.sqlite").resolve(strict=True)
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn, conn:
        row = conn.execute("SELECT goal_id,objective,status FROM thread_goals WHERE thread_id=?",
                           (thread,)).fetchone()
    allowed = ("paused",) if paused_only else ("paused", "active")
    if not row or row[0] != native or row[1] != expected or row[2] not in allowed:
        raise ValueError("goal changed or inactive")
    members = plan["members"]
    if not isinstance(members, list) or not 1 <= len(members) <= 256 or len(set(members)) != len(members):
        raise ValueError("invalid graph membership")
    if not all(re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", key) for key in [plan["goal"], *members]):
        raise ValueError("invalid graph identifiers")
    if type(plan["revision"]) is not int or plan["revision"] < 1:
        raise ValueError("invalid revision")
    state, selected = plan["state"], plan["selected"]
    if state == "ready" and selected in members and selected in plan["ready"] and selected not in plan["waiting"]:
        pass
    elif state not in ("verify", "waiting") or selected is not None or plan["ready"]:
        raise ValueError("inconsistent selection")
    if plan["reconcile"]:
        state, selected = "waiting", None
    data = dict(thread=thread, native=native, objective=expected, group=plan["goal"],
                revision=plan["revision"], state=state, selected=selected, members=members)
    directory = home / "goal-graph"
    directory.mkdir(mode=0o700, exist_ok=True)
    target = directory / (thread + ".json")
    if target.exists():
        previous = json.loads(target.read_text())
        if previous["native"] == native:
            if previous["group"] != data["group"] or previous["revision"] > data["revision"]:
                raise ValueError("stale revision or other group")
            if previous["revision"] == data["revision"] and any(previous[k] != v for k, v in data.items()):
                raise ValueError("conflicting revision")
    data["expires"] = int(time.time()) + 3600
    with tempfile.NamedTemporaryFile("w", dir=directory, delete=False) as out:
        json.dump(data, out)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, target)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sqlite_home", type=Path)
    parser.add_argument("thread")
    parser.add_argument("native_goal")
    parser.add_argument("objective")
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    print(publish(args.sqlite_home, args.thread, args.native_goal, args.objective,
                  json.loads(args.checkpoint.read_text()))["state"])
