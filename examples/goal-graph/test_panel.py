"""Exercise a staged CAT runtime with an isolated native database and no provider."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import uuid
from contextlib import closing

node, runtime = map(Path, sys.argv[1:])
watch = Path(__file__).with_name('cat_panel.mjs')
thread, native = str(uuid.uuid4()), str(uuid.uuid4())
scope = dict(sessionID=thread, workspace="demo")
root = "codex-goal-" + native

def writer(history, key, parent, revision):
    subprocess.run([node, "--input-type=module", "-e", """
      const [path, dir, message] = process.argv.slice(1)
      const store = (await import(path)).openStore(dir)
      store.append(JSON.parse(message))
      store.close()
    """, runtime / 'opencode/store.ts', history, json.dumps(dict(**scope, operationID="add-"+key,
        expectedRevision=revision, change=dict(type="structure", assign=[], add=[dict(taskId=key,
        parentTaskId=parent, title="Validate "+key, outcome="Passed", criteria=["Passed"],
        role="task", priority=2, important=False, confirmation="optional")])) )], check=True, env={})

def launch(home, history):
    return subprocess.Popen([node, watch, home, thread, history, "demo", runtime],
                            stdout=subprocess.PIPE, text=True, env={})

with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    history = home / "history"
    request = dict(**scope, version=1, method="bind", nativeId=native, objective="Review")
    reply = subprocess.check_output([node, runtime / "codex/adapter/server.ts", history, "demo", thread],
                                   input=json.dumps(request), text=True, env={})
    assert json.loads(reply)["result"]["ok"]
    with closing(sqlite3.connect(home / "goals_1.sqlite", isolation_level=None)) as db:
        db.execute("CREATE TABLE thread_goals(thread_id,goal_id,objective,status)")
        db.execute("INSERT INTO thread_goals VALUES(?,?,?,?)",(thread,native,"Review","paused"))
        path = home / "goal-graph" / (thread+".json")
        path.parent.mkdir()
        binding = dict(thread=thread,native=native,group=root,objective="Review",revision=1,expires=0)
        path.write_text(json.dumps(binding))
        original = path.read_bytes()
        writer(history, "7", root, 1)
        with launch(home, history) as proc:
            try:
                first = json.loads(proc.stdout.readline())
                assert first["revision"] == 2 and len(first["update"]["plan"]) == 2
                writer(history, "7.20", "7", 2)
                writer(history, "7.20.1", "7.20", 3)
                for line in proc.stdout:
                    if line.strip() and json.loads(line)["revision"] == 4:
                        final = json.loads(line)
                        break
                assert [r["step"].split()[0] for r in final["update"]["plan"]] == ["G1.","7.","7.20.","7.20.1."]
                assert all(r["status"]=="pending" for r in final["update"]["plan"])
                db.execute("UPDATE thread_goals SET goal_id=?", (str(uuid.uuid4()),))
                assert proc.wait(timeout=4) != 0
            finally:
                proc.terminate()
        db.execute("UPDATE thread_goals SET goal_id=?", (native,))
        with launch(home, history) as proc:
            try:
                assert json.loads(proc.stdout.readline()) == final
            finally:
                proc.terminate()
        assert path.read_bytes() == original
        path.write_text(json.dumps(dict(binding, revision=5)))
        with launch(home, history) as proc:
            assert proc.wait(timeout=4) != 0 and not proc.stdout.read()
        print("PASS paused, nested append, changed binding, restart, unchanged lease, stale revision")
