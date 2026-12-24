"""Run a real app-server with an isolated home and a loopback Responses fixture."""
import base64
from datetime import datetime, timezone
import http.server
import json
import os
from pathlib import Path
import sqlite3
from contextlib import closing
import subprocess
import sys
import tempfile
import threading
import time

from publish import publish


def exercise(binary, mode):
    cat = mode == "cat"
    if cat:
        mode = "recover"
    prompts = []
    times = []
    reads = []
    child_requests = []
    blocked = mode in ("configured", "invalid_settings", "missing", "stale", "weekly", "short", "cap", "smaller", "manual")

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path.split("?")[0].endswith("/models"):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"models":[]}')
                return
            if not self.path.split("?")[0].endswith("/usage"):
                self.send_error(404)
                return
            reads.append(time.monotonic())

            def window(seconds, limit):
                remaining = -1 if mode == "stale" else 600
                return dict(limit_window_seconds=seconds, reset_after_seconds=remaining,
                            reset_at=int(time.time()) + remaining, used_percent=90 if limit else 89)

            data = dict(allowed=True, limit_reached=False,
                        primary_window=window(18000, mode == "short"),
                        secondary_window=window(604800, mode in ("weekly", "manual") or
                                                (mode == "retry_limit" and bool(prompts))))
            if mode == "missing":
                del data["secondary_window"]
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(dict(plan_type="pro", rate_limit=data)).encode())

        def do_POST(self):
            if self.path.split("?")[0] != "/v1/responses":
                self.send_error(404)
                return
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            times.append(time.monotonic())
            prompts.append(json.dumps(json.loads(raw)))
            if mode.startswith("child") and "CHILD_MARKER" in prompts[-1] and "call_spawn" not in prompts[-1]:
                child_requests.append(prompts[-1])
            if len(prompts) > (6 if mode.startswith("child") else 3):
                self.send_error(400)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            events = [{"type": "response.created", "response": {"id": "resp_demo"}},
                      {"type": "response.failed", "response": {"id": "resp_demo", "status": "failed",
                       "error": {"code": "server_is_overloaded", "message": "Server overloaded"}}}]
            if mode == "disconnect" and len(prompts) == 1:
                self.close_connection = True
                return
            if mode == "dispatch" and len(prompts) == 1:
                events[1:] = [
                    dict(type="response.output_item.done", item=dict(
                        type="function_call", name="exec_command", call_id="call_demo",
                        arguments=json.dumps(dict(cmd="printf %s%s DEMO_ DONE")))),
                    dict(type="response.completed", response=dict(
                        id="resp_demo", usage=dict(input_tokens=4, output_tokens=2, total_tokens=6))),
                ]
            if mode == "unknown":
                events[1]["response"]["error"] = dict(code="unknown_error", message="Demo failure")
            if mode == "change":
                publish(home, tid, gid, "Demo", dict(plan, revision=2))
            if mode == "manual" or (mode in ("recover", "disconnect") and len(prompts) == 2) or (mode == "late" and len(prompts) == 3):
                if mode != "manual":
                    publish(home, tid, gid, "Demo", dict(plan, revision=plan["revision"] + 1, state="waiting", selected=None, ready=[]))
                events[1:] = [
                    {"type":"response.output_item.done", "item":{"type":"message", "role":"assistant",
                     "id":"msg_demo", "content":[{"type":"output_text", "text":"Recovered demo"}]}},
                    {"type":"response.completed", "response":{"id":"resp_demo",
                     "usage":{"input_tokens":4, "output_tokens":2, "total_tokens":6}}}]
            if mode.startswith("child"):
                usage = dict(input_tokens=4, output_tokens=2, total_tokens=6)
                if len(prompts) == 1:
                    publish(home, tid, gid, "Demo", dict(plan, revision=plan["revision"] + 1, state="waiting", selected=None, ready=[]))
                    item = dict(type="function_call", namespace="multi_agent_v1", name="spawn_agent",
                                call_id="call_spawn", arguments=json.dumps(dict(
                                    message="CHILD_MARKER", task_name="child", fork_turns="none")))
                elif child_requests and prompts[-1] == child_requests[0]:
                    total = 30000 if mode == "child_cap" else 29999
                    usage = dict(input_tokens=total-2, output_tokens=2, total_tokens=total)
                    item = dict(type="function_call", name="exec_command", call_id="call_child",
                                arguments=json.dumps(dict(cmd="printf child")))
                else:
                    item = dict(type="message", role="assistant", id="msg_end",
                                content=[dict(type="output_text", text="Demo complete")])
                events[1:] = [dict(type="response.output_item.done", item=item),
                              dict(type="response.completed", response=dict(id="resp_end", usage=usage))]
            for event in events:
                self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())

    with tempfile.TemporaryDirectory() as tmp, http.server.HTTPServer(("127.0.0.1", 0), Handler) as server:
        home = Path(tmp)
        if mode in ("configured", "invalid_settings"):
            (home / "automation-budget.conf").write_text(
                "weekly_percent=89" if mode == "configured" else "goal_tokens=invalid")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/v1"
        def encode(data):
            return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")

        claims = {"https://api.openai.com/auth": {"chatgpt_plan_type": "pro", "chatgpt_account_id": "demo"}}
        token = encode({"alg": "none"}) + "." + encode(claims) + ".ZGVtbw"
        (home / "auth.json").write_text(json.dumps(dict(
            auth_mode="chatgpt", last_refresh=datetime.now(timezone.utc).isoformat(),
            tokens=dict(id_token=token, access_token="fixture", refresh_token="fixture", account_id="demo"))))
        (home / "config.toml").write_text(f"""
chatgpt_base_url = "http://127.0.0.1:{server.server_port}/backend-api"
cli_auth_credentials_store = "file"
model = "fixture"
model_provider = "fixture"
features.plugins = false
[model_providers.fixture]
name = "fixture"
base_url = "{url}"
wire_api = "responses"
requires_openai_auth = false
stream_max_retries = 0
request_max_retries = 0
""")
        proc = subprocess.Popen([binary, "app-server"], cwd=home, text=True, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, env=dict(HOME=tmp, CODEX_HOME=tmp, PATH=os.environ["PATH"]))
        try:
            def call(method, **params):
                proc.stdin.write(json.dumps(dict(id=1, method=method, params=params)) + "\n")
                proc.stdin.flush()
                for line in proc.stdout:
                    reply = json.loads(line)
                    if reply.get("id") == 1 and not reply.get("method"):
                        assert "error" not in reply, reply
                        return reply["result"]
                raise RuntimeError("app-server exited")

            call("initialize", clientInfo=dict(name="fixture", version="1"), capabilities=dict(experimentalApi=True))
            proc.stdin.write('{"method":"initialized"}\n')
            tid = call("thread/start", cwd=tmp, model="fixture", modelProvider="fixture")["thread"]["id"]
            target = dict(threadId=tid, origin="user")
            call("thread/goal/set", **target, status="paused", objective="Demo")
            with closing(sqlite3.connect(home / "goals_1.sqlite")) as db, db:
                gid = db.execute("SELECT goal_id FROM thread_goals WHERE thread_id=?", (tid,)).fetchone()[0]
            plan = dict(goal="demo", revision=1, members=["1","2"], state="ready", selected="2",
                        ready=["2"], waiting={}, reconcile={})
            if mode == "wait":
                plan["reconcile"] = {"1": "running"}
            if cat:
                from cat_checkpoint import checkpoint
                node = Path(os.environ["CAT_NODE"])
                helper = Path(os.environ["CAT_CODEX_HELPER"])
                directory = home / "journal"
                directory.mkdir(mode=0o700)
                args = (home, node, helper, directory, "fixture", tid, gid)
                root = "codex-goal-" + gid
                # Refuse a competing writer before creating any journal events.
                publish(home, tid, gid, "Demo", plan)
                target_file = home / "goal-graph" / (tid + ".json")
                original = target_file.read_bytes()
                try:
                    checkpoint(*args, bind=True)
                except ValueError as exc:
                    assert "scheduler" in str(exc)
                else:
                    raise AssertionError("Replaced another scheduler")
                assert not list(directory.iterdir()) and target_file.read_bytes() == original
                backup = home / "previous.json"
                target_file.replace(backup)
                assert checkpoint(*args, bind=True)["members"] == [root]
                subprocess.run([node, "--input-type=module", "-e", """
                    import { pathToFileURL } from "node:url"
                    const [, source, directory, sessionID, parentTaskId] = process.argv
                    const { openStore } = await import(pathToFileURL(source).href)
                    const store = openStore(directory)
                    store.append({workspace:"fixture", sessionID, expectedRevision:1, operationID:"tree",
                      change:{type:"structure", assign:[], add:[{taskId:"7.20", parentTaskId,
                        title:"Verify fixture", outcome:"Verified", criteria:["Passed"],
                        role:"task", confirmation:"required", priority:2, important:false}]}})
                    store.close()
                """, helper.parents[2] / "opencode/store.ts", directory, tid, root], check=True, env={})
                plan = checkpoint(*args)
                assert plan["selected"] == "7.20" and plan["members"] == [root, "7.20"]
                assert checkpoint(*args)["revision"] == plan["revision"] == 2
            elif mode != "baseline":
                publish(home, tid, gid, "Demo", plan)
            if mode == "revision":
                for slot in (0, 1):
                    (home / "goal-graph" / f"{tid}-{gid}-1-{slot}.retry").touch()
                publish(home, tid, gid, "Demo", dict(plan, revision=2))
            if mode == "expired":
                path = home / "goal-graph" / (tid + ".json")
                path.write_text(json.dumps(dict(json.loads(path.read_text()), expires=1)))
            if mode in ("cap", "smaller"):
                with closing(sqlite3.connect(home / "goals_1.sqlite")) as db, db:
                    db.execute("UPDATE thread_goals SET tokens_used=?, token_budget=? WHERE thread_id=?",
                               (200000, None, tid) if mode == "cap" else (500, 500, tid))
            if mode == "child_busy":
                import fcntl
                lock = (home / "automation-agent.lock").open("a")
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if mode != "pause":
                call("thread/goal/set", **target, status="active")
            if cat:
                try:
                    checkpoint(*args)
                except ValueError as exc:
                    assert "Pause" in str(exc)
                else:
                    raise AssertionError("Published to an active goal")
            if mode.startswith("child"):
                time.sleep(5)
                print(mode, len(prompts), len(child_requests), flush=True)
                if mode == "child_busy":
                    lock.close()
                    assert not child_requests and any("call_spawn" in p for p in prompts)
                    return
                goal = call("thread/goal/get", threadId=tid)["goal"]
                print("goal tokens", goal["tokensUsed"], flush=True)
                assert goal["tokensUsed"] == (30012 if mode == "child_cap" else 30017)
                assert len(child_requests) == (1 if mode == "child_cap" else 2)
                if mode != "child_cap":
                    assert "call_child" in child_requests[1]
                return
            if blocked:
                time.sleep(2)
                assert not prompts, (mode, len(prompts))
                if mode not in ("cap", "smaller", "invalid_settings"):
                    assert reads, mode
                if mode == "manual":
                    call("turn/start", threadId=tid, input=[dict(type="text", text="Manual request")])
                    for _ in range(50):
                        time.sleep(0.1)
                        turns = call("thread/read", threadId=tid, includeTurns=True)["thread"]["turns"]
                        if turns and turns[-1]["status"] == "completed":
                            break
                    assert len(prompts) == 1 and "Manual request" in prompts[0]
                    assert "Recovered demo" in json.dumps(turns[-1])
                print(mode, "automatic requests 0", "manual requests", len(prompts), flush=True)
                return
            until = time.monotonic() + (1.5 if mode in ("wait","pause","expired") else 17)
            while time.monotonic() < until:
                time.sleep(0.1)
                status = call("thread/goal/get", threadId=tid)["goal"]["status"]
                if mode == "pause_retry" and len(prompts) == 1 and status == "active":
                    call("thread/goal/set", **target, status="paused")
                    time.sleep(2.5)
                    status = call("thread/goal/get", threadId=tid)["goal"]["status"]
                    break
                if mode in ("recover","late","disconnect") and len(prompts) >= (3 if mode == "late" else 2):
                    time.sleep(0.5)
                    status = call("thread/goal/get", threadId=tid)["goal"]["status"]
                    break
                if status == "blocked":
                    break
            expected = {"retry_limit": (1,"blocked"), "unknown": (1,"blocked"), "dispatch": (2,"blocked"), "change": (1,"blocked"), "recover": (2,"active"), "ready": (3,"blocked"), "revision": (3,"blocked"), "late": (3,"active"), "disconnect": (2,"active"), "pause_retry": (1,"paused"), "baseline": (1,"blocked"), "pause": (0,"paused"),
                        "wait": (0,"active"), "expired": (0,"active")}[mode]
            print(mode, len(prompts), status, flush=True)
            assert (len(prompts),status) == expected
            if mode == "dispatch":
                assert "call_demo" in prompts[1] and "function_call_output" in prompts[1] and "DEMO_DONE" in prompts[1]
                assert not list((home / "goal-graph").glob("*.retry"))
                return
            for start, end, minimum in zip(times, times[1:], [2,8]):
                assert end - start >= minimum - 0.05, times
            if mode in ("recover", "late", "disconnect"):
                history = call("thread/read", threadId=tid, includeTurns=True)["thread"]["turns"]
                assert history[-1]["status"] == "completed" and "Recovered demo" in json.dumps(history[-1])
            if mode in ("ready", "recover", "late", "disconnect"):
                label, next_id = (f"{root} revision 2", "7.20") if cat else ("demo revision 1", "2")
                assert all(f"Local task graph {label}" in p and f"Next: {next_id}" in p for p in prompts)
                if cat:
                    call("thread/goal/set", **target, status="paused")
                    backup.replace(target_file)
                    assert target_file.read_bytes() == original
                    print("CAT rollback restored the prior checkpoint", flush=True)
                    print("CAT child 7.20 in both requests, revision 2", flush=True)
                assert len(list((home / "goal-graph").glob("*.retry"))) == len(prompts) - 1
        finally:
            proc.terminate()
            proc.wait(timeout=5)
            server.shutdown()


if __name__ == "__main__":
    for case in sys.argv[2:] or ["configured", "invalid_settings", "child_ok","child_cap","missing","stale","weekly","short","cap","smaller","manual","retry_limit","baseline","ready","pause","wait","expired","change","recover","late","revision","pause_retry","disconnect","unknown","dispatch"]:
        exercise(str(Path(sys.argv[1]).resolve()), case)
