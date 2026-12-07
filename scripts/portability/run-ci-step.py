"""Stream command output and make the last failure lines visible in Checks."""

from collections import deque
import subprocess
import sys


def main():
    tail = deque(maxlen=18)
    with subprocess.Popen(sys.argv[1:], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", errors="replace") as process:
        for line in process.stdout:
            print(line, end="", flush=True)
            tail.append(line)
        status = process.wait()
    if status:
        message = "".join(tail).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error::{message}", flush=True)
    return status


if __name__ == "__main__":
    sys.exit(main())
