# Codex CLI Tweaks

Patches, build recipes, and example settings for the [Codex CLI](https://github.com/openai/codex). This patch series targets [Codex 0.177.3](https://github.com/openai/codex/releases/tag/rust-v0.177.3) at commit `58a34cdec07973026e933ce8ee6d436df11d22b9`.

## Contents

- [Requirements and decisions](#requirements-and-decisions)
- [Patch series](#patch-series)
- [Build for Linux x86-64](#build-for-linux-x86-64)
- [Status line](#status-line)
- [External link handler](#external-link-handler)
- [Line breaks in Kitty](#line-breaks-in-kitty)
- [Scheduled turns](#scheduled-turns)
- [Installation and rollback](#installation-and-rollback)
- [Verification](#verification)
- [License](#license)

## Requirements and decisions

The [requirements catalog](docs/requirements.md) describes expected agent behavior and how to verify it. [Architecture decision records](docs/adr/README.md) explain choices that affect release and maintenance. English is the project language for documentation, comments, and commit messages. Published examples and test fixtures use synthetic data.

## Patch series

The [series file](patches/series) defines the application order. The
[patch guide](docs/patches.md) explains what each patch changes and how to
verify it. The [screenshot gallery](docs/screenshots.md) shows all patches
and both goal layouts with sample data on one page.

## Build for Linux x86-64

Run the following from the root of this repository with Git, Bash, and [Podman](https://podman.io/) installed. The preparation script verifies the upstream tag, exports a clean source tree, and applies the patches. Choose a new destination directory for each preparation.

```bash
mkdir -p work
git clone --branch rust-v0.177.3 --depth 1 --no-checkout \
    https://github.com/openai/codex.git work/upstream
./scripts/prepare-source.sh work/upstream work/source

podman build -t localhost/codex-cli-tweaks:0.177.3 -f Containerfile .
podman run --rm --cpus 3 \
    -v "$PWD/work/source:/src:Z" \
    -v "$PWD/scripts/build-release.sh:/build-release.sh:ro,Z" \
    -w /src localhost/codex-cli-tweaks:0.177.3 bash /build-release.sh
```

The container uses Rust 1.99.1. The release script verifies the V8 artifacts against the pinned source manifest and runs Cargo with `--locked`. The Linux GNU executable, separate debug symbols archive, and `SHA256SUMS` are written to `work/source/build-output/`. To verify the V8 downloads without compiling, append `preflight` after `/build-release.sh`. The base image and Debian packages can change over time, which can change the binary checksum.

## Status line

The [personal status line guide](docs/statusline.md) includes a Spotlight screenshot with fictional values and explains every field. The example uses a local [MCP provider](examples/statusline/statusline-provider.py), a [formatting script](examples/statusline/statusline.sh), and a [TOML fragment](examples/statusline/config.toml). It requires Python 3 and uses Git to display the branch, repository link, commit divergence from upstream, and working-tree status. An optional quota label shows available saved resets.

Copy both scripts to one directory. Merge the example fields into the corresponding sections of your Codex configuration and set the absolute path to the Python script. Restart Codex to load the provider. Subsequent edits to `statusline.sh` take effect on the next status-line refresh. The example displays the reset time in UTC+3 and uses the process locale for weekday names.

## External link handler

Patch 0027 lets the Codex TUI pass the original URI from a Ctrl-click to a
local executable. On Linux, launch the patched TUI with the system opener:

```sh
CODEX_LINK_HANDLER=xdg-open codex
```

Source links with a line or column still open in the editor. The handler
runs on the TUI host, including when a local TUI uses a remote app-server.
See the [patch guide](docs/patches.md#27-external-link-handler) for custom
routing rules and the [Spotlight screenshot](docs/screenshots.md#27-external-link-handler)
for the link types.

## Line breaks in Kitty

With these optional [Kitty key mappings](https://sw.kovidgoyal.net/kitty/conf/), Shift+Enter splits the Codex draft at the cursor. Ctrl+Enter moves to the end of the current logical line and inserts a line break there. Ctrl+Shift+Enter opens an empty line above the current logical line and puts the cursor there. The mappings apply to the Kitty instance and may also affect other applications in that terminal.

```conf
map shift+enter send_text all \x1b[13;2u
map ctrl+enter send_text all \x1b[F\x1b[13;2u
map ctrl+shift+enter send_text all \x1b[H\x1b[13;2u\x1b[A
```

With Kitty remote control enabled, run `kitten @ load-config` to apply the mappings. To verify them, type a draft, place the cursor between two characters, and check where each key opens a line. All three shortcuts keep the draft in the composer.

## Scheduled turns

Schedule prompts in existing Codex sessions and verify that the answer reaches the same conversation. The Linux example uses a user systemd timer and a local app server. The guide covers setup and the behavior to preserve when implementing the scheduler on another OS. [Scheduler guide](docs/scheduler.md)

## Installation and rollback

From the artifact directory, run `sha256sum -c SHA256SUMS` and `./codex --version`. Test the new binary with a separate Codex profile. Set `target` to the existing executable you intend to replace. If you launch Codex through a symlink, specify the executable the symlink points to.

```bash
set -e
target="$HOME/.local/bin/codex"
backup=$(mktemp -d "$(dirname -- "$target")/codex-backup.XXXXXXXX")
cp -p -- "$target" "$backup/codex"
(cd "$backup" && sha256sum codex > SHA256SUMS)
cmp -- "$target" "$backup/codex"

staged=$(mktemp "${target}.new.XXXXXXXX")
install -m 0755 ./codex "$staged"
cmp -- ./codex "$staged"
mv -fT -- "$staged" "$target"
printf 'Backup directory: %s\n' "$backup"
```

To roll back, run the following in the same Bash shell. In a new shell, first set `target` to the installed path and `backup` to the directory printed during installation.

```bash
set -e
(cd "$backup" && sha256sum -c SHA256SUMS)
staged=$(mktemp "${target}.rollback.XXXXXXXX")
cp -p -- "$backup/codex" "$staged"
cmp -- "$backup/codex" "$staged"
mv -fT -- "$staged" "$target"
"$target" --version
```

Restart the TUI after replacement. If you also update your status-line script, back it up separately.

## Verification

The 0.177.3 series reproduces the tested Linux source tree from the pinned Git tag. The release passed isolated TUI checks for local links and editor positions, one-row scrolling, reasoning and undo shortcuts, Agents/Resume/Fork search, the first HTTP 429 retry, the task panel and saved plan, the personal status line, and compaction from the TUI and queue. Additional checks covered task counter hover, two running clients observing a redeemed reset, and recovery or fallback after a slow MCP read. The gallery uses synthetic sessions and data.

The previously tested binary had SHA-256 `025e8473512eded9b2ea9bc6b9d587de32ab229f7dabff775f8329d0bf9a2c9c`. The English label loader was tested separately. The localized series was built and checked in real isolated terminals at 52 and 134 columns. The checks confirmed live task estimates, updates, cold resume, fork, empty-state feedback, and Ctrl+Click on status-line links.

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
