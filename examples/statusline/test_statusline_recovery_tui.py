"""Exercise a slow status-line provider in a real Codex TUI under Xvfb."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Lock, Thread
import time

URI = "ui://statusline-test/footer"
TIMEOUT_NOTICE = "Status line timed out"


def run_provider(root, scenario):
    reads = 0
    output = Lock()

    def reply(request_id, result, delay=0):
        time.sleep(delay)
        with output:
            print(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}), flush=True)

    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        method = request["method"]
        if method == "initialize":
            result = {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "Status line test", "version": "1"},
            }
        elif method == "tools/list":
            result = {"tools": [{
                "name": "statusline",
                "description": "Fixture footer",
                "inputSchema": {"type": "object"},
                "_meta": {"openai/ui": {"entrypoints": [
                    {"type": "statusline", "resourceUri": URI},
                ]}},
            }]}
        elif method == "resources/read":
            reads += 1
            (root / "reads").write_text(str(reads))
            labels = {1: "Preview ready", 2: "Expired preview", 3: "Preview updated"}
            result = {"contents": [{
                "uri": URI,
                "mimeType": "application/json",
                "text": json.dumps(labels.get(reads, "Preview updated")),
            }]}
            if reads == 2:
                delay = {"baseline": 1.5, "recover": 5.25, "fallback": 15}[scenario]
                Thread(target=reply, args=(request["id"], result, delay), daemon=True).start()
                continue
        else:
            result = {}
        reply(request["id"], result)


def check_tui(binary, scenario, captures=None):
    with tempfile.TemporaryDirectory(prefix="footer-", dir=os.environ.get("TMPDIR")) as path:
        root = Path(path)
        home = root / "home"
        workspace = root / "storybook"
        home.mkdir()
        workspace.mkdir()
        script = str(Path(__file__).resolve())
        endpoint = f"unix:{root}/k.sock"
        (home / "config.toml").write_text(f"""
check_for_update_on_startup = false
model_provider = "fixture"
model = "gpt-5.4"
features.tui_workspace = false
features.hooks = false
features.tui_extensions_statusline = true
[model_providers.fixture]
name = "Fixture"
base_url = "http://127.0.0.1:9/v1"
wire_api = "responses"
requires_openai_auth = false
[tui]
notifications = false
status_line = ["model-with-reasoning"]
status_line_provider = {{ server = "probe", tool = "statusline" }}
[mcp_servers.probe]
command = {json.dumps(sys.executable)}
args = {json.dumps([script, "provider", str(root), scenario])}
[projects.{json.dumps(str(workspace))}]
trust_level = "trusted"
""")
        env = dict(os.environ, HOME=str(root), CODEX_HOME=str(home), LANG="C.UTF-8")
        for key in ("OPENAI_API_KEY", "CODEX_API_KEY", "KITTY_WINDOW_ID", "KITTY_LISTEN_ON"):
            env.pop(key, None)
        with (root / "kitty.log").open("w") as log:
            process = subprocess.Popen([
                "kitty", "--config", "NONE", "--hold",
                "-o", "linux_display_server=x11", "-o", "remember_window_size=no",
                "-o", "initial_window_width=95c", "-o", "initial_window_height=14c",
                "-o", "allow_remote_control=socket-only", "--listen-on", endpoint,
                binary, "--no-daemon", "-C", str(workspace), "-a", "never",
            ], env=env, stdout=log, stderr=log)
            try:
                def kitten(*args):
                    return subprocess.run(
                        ["kitten", "@", "--to", endpoint, *args],
                        capture_output=True, text=True, timeout=2,
                    ).stdout

                def screen():
                    return kitten("get-text", "--extent", "screen")

                def capture(name):
                    if captures is None:
                        return
                    info = json.loads(kitten("ls"))[0]
                    grid = info["tabs"][0]["windows"][0]
                    window = str(info["platform_window_id"])
                    geometry = subprocess.check_output(
                        ["xdotool", "getwindowgeometry", "--shell", window], text=True, timeout=2,
                    )
                    size = dict(line.split("=", 1) for line in geometry.splitlines() if "=" in line)
                    rows = screen().splitlines()
                    assert not any(token in "\n".join(rows) for token in (
                        "/home/", "/tmp/", "coordinator",
                    )), rows
                    subprocess.run(
                        ["import", "-window", window, "-strip", str(captures / f"{name}.png")],
                        check=True, timeout=3,
                    )
                    (captures / f"{name}.json").write_text(json.dumps({
                        "rows": rows,
                        "cell_width": int(size["WIDTH"]) // grid["columns"],
                        "cell_height": int(size["HEIGHT"]) // grid["lines"],
                    }))

                def wait_for(predicate, seconds):
                    end = time.monotonic() + seconds
                    last = ""
                    while time.monotonic() < end:
                        last = screen()
                        if predicate(last):
                            return last
                        time.sleep(0.1)
                    raise AssertionError((scenario, last, (root / "kitty.log").read_text()))

                wait_for(lambda value: "Preview ready" in value, 10)
                wait_for(lambda _: (root / "reads").read_text() == "2", 4)
                started = time.monotonic()
                if scenario == "baseline":
                    wait_for(lambda value: TIMEOUT_NOTICE in value, 4)
                    failure_seconds = time.monotonic() - started
                    time.sleep(2)
                    assert (root / "reads").read_text() == "2"
                    print(f"PASS baseline ({failure_seconds:.2f} s to stop polling)")
                    return
                elif scenario == "recover":
                    while time.monotonic() - started < 5.4:
                        value = screen()
                        assert "Preview ready" in value and "Expired preview" not in value, value
                        time.sleep(0.1)
                    capture("20-statusline-waiting")
                    wait_for(lambda value: "Preview updated" in value, 5)
                    assert int((root / "reads").read_text()) >= 3
                    capture("20-statusline-recovered")
                else:
                    value = wait_for(
                        lambda value: "gpt-5.4" in "\n".join(value.splitlines()[-4:]).lower()
                        and "Preview ready" not in value,
                        10,
                    )
                    time.sleep(2)
                    assert int((root / "reads").read_text()) == 2, value
                print(f"PASS {scenario} ({time.monotonic() - started:.2f} s from delayed read)")
            finally:
                process.terminate()
                process.wait(timeout=5)


if __name__ == "__main__":
    if sys.argv[1] == "provider":
        run_provider(Path(sys.argv[2]), sys.argv[3])
    else:
        captures = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else None
        if captures is not None:
            captures.mkdir(parents=True, exist_ok=True)
        check_tui(str(Path(sys.argv[1]).resolve()), sys.argv[2], captures)
