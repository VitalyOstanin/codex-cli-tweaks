"""Confirm native Windows compatibility limits of the CCT example."""

import json
from pathlib import Path
import platform
import selectors
from shutil import which
import subprocess
import sys


def main():
    assert sys.platform == "win32", sys.platform
    provider = Path(sys.argv[1]).resolve() / "statusline-provider.py"
    request = {
        "jsonrpc": "2.0", "id": 1, "method": "resources/read",
        "params": {"uri": "ui://personal-statusline/footer"},
    }
    response = subprocess.run(
        [sys.executable, str(provider)], input=json.dumps(request) + "\n",
        capture_output=True, text=True, timeout=10, check=True,
    )
    assert json.loads(response.stdout)["result"]["contents"][0]["text"] == "null", response
    assert "statusline.sh: FileNotFoundError" in response.stderr, response.stderr
    print(f"PASS Windows {platform.version()}: MCP responds, POSIX renderer is unavailable")
    with subprocess.Popen([sys.executable, "-c", "print('pipe ready')"], stdout=subprocess.PIPE) as child:
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout, selectors.EVENT_READ)
            try:
                selector.select(1)
            except OSError as error:
                assert error.winerror == 10038, error
                print("PASS Windows: selector cannot wait on a subprocess pipe (WinError 10038)")
            else:
                raise AssertionError("This selector accepts the subprocess pipe")
        stdout, _ = child.communicate(timeout=3)
        assert child.returncode == 0 and b"pipe ready" in stdout
    print("Rust tools on PATH:", ", ".join(tool for tool in ("cargo", "rustc", "cl") if which(tool)) or "none")


if __name__ == "__main__":
    main()
