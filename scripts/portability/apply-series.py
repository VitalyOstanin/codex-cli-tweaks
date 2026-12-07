"""Apply the pinned CCT series inside an independent upstream checkout."""

from pathlib import Path
import subprocess
import sys


def main():
    source = Path(sys.argv[1]).resolve()
    patch_dir = Path(__file__).resolve().parents[2] / "patches"
    base = "2d42293d1d32079068f1e4ed8aa70fdbf146ec01"
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    if head != base:
        raise RuntimeError(f"Expected upstream {base}, got {head}")
    if sys.platform == "win32":
        # The independent checkout is disposable and patches use upstream LF context.
        subprocess.run(["git", "-c", "core.autocrlf=false", "checkout-index", "--force", "--all"],
                       cwd=source, check=True)
    for patch in (patch_dir / "series").read_text().splitlines():
        print(f"Applying {patch}", flush=True)
        data = (patch_dir / patch).read_bytes().replace(b"\r\n", b"\n")
        subprocess.run(["git", "apply", "--whitespace=error", "-"], cwd=source, input=data, check=True)


if __name__ == "__main__":
    main()
