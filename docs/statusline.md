# Personal multiline status line

## Contents

- [Spotlight](#spotlight)
- [Field reference](#field-reference)
- [Components and data flow](#components-and-data-flow)
- [Active Git project](#active-git-project)
- [Configuration and refresh](#configuration-and-refresh)
- [Read timeouts and recovery](#read-timeouts-and-recovery)
- [Platform support](#platform-support)

## Spotlight

![Fictional personal status line with Spotlight captions for the session, goal, quotas, Git, tasks, model, and version](screenshots/10-personal-statusline-fields.png)

The session and goal appear first. A long goal can use the space after the session title and one additional row. If it exceeds that space, an ellipsis marks the overflow. The resource area groups context, quotas, and Git on the left and right-aligns tasks, model, and version when space permits. At widths that cannot fit a saved reset inline, the complete weekly field can use one separate row before the final resource row. If a long goal already uses that row, the saved reset appears only when it fits inline. Compact layouts shorten values or hide fields to fit. The [gallery](screenshots.md#10-multiline-status-line) includes short and long goals.

## Field reference

| No. | Field | What it shows |
| --- | --- | --- |
| 1 | Session | The current session title. |
| 2 | Goal status | The lifecycle state of the current session's goal. |
| 3 | Goal objective | The goal text, with up to one continuation row. |
| 4 | `ctx:` | The share of the model's context window in use. Green through 40%, yellow above 40%, and red above 60%. |
| 5 | `7d:` | The share of the weekly quota used. Green by default, yellow when usage exceeds elapsed time, and red above 80% usage. |
| 6 | Weekly time elapsed | The first percentage inside the square brackets. It counts time in the weekly window. |
| 7 | Weekly time remaining | The days and hours until the weekly reset. |
| 8 | Weekly reset | The weekday, date, and time in UTC+3. The provider uses the process locale for the weekday and falls back to English. |
| 9 | Saved resets | Shows a positive available count and its expiry in UTC+3 when known. A single available reset uses `Limit reset expires …`. Zero and unknown counts are hidden. |
| 10 | `5h:` | The share of the five-hour quota used, when the account reports this window. Parentheses show elapsed percentage, time remaining, and reset time. |
| 11 | Project | The active Git project's name, with the session working directory as a fallback. Ctrl+Click opens a recognized GitHub, GitLab, or Gitea repository web URL. SSH remotes on recognized hosts can also produce web links. |
| 12 | Git branch | The branch checked out in the selected project. |
| 13 | Git status | `↑` and `↓` count commits ahead of and behind the configured upstream using local refs. `clean` and `dirty` describe the working tree, including staged and untracked changes. `no upstream` means the branch has no tracking branch. `upstream ?` means Git did not report divergence. |
| 14 | Tasks | Completed plan items over total items, or `No tasks` when the plan is empty. The indicator can toggle the task panel. |
| 15 | Model and reasoning | The model, its reasoning effort, and its service tier when present. GPT-6.2-Sol is green and Astra is red. |
| 16 | Version | The running Codex CLI version. |
| 17 | `Overloaded 1/5` | During a retry caused by server overload, the red indicator shows the retry number and, when available, the retry limit. It appears immediately before the task indicator on the final row and clears when the response resumes or the turn ends. |

## Components and data flow

- [`statusline-provider.py`](../examples/statusline/statusline-provider.py) is a local MCP server over standard input and output. Codex calls its status-line resource with a snapshot of the visible session, goal, width, model, context, quotas, and plan counts. The server starts the neighboring shell script for every resource read, passes the snapshot as JSON on standard input, and returns the display tree from the script's standard output. The renderer gets up to 650 ms. If it fails, the server can reuse the last valid tree for the same session.
- [`statusline.sh`](../examples/statusline/statusline.sh) formats that snapshot. It uses Python 3 and local Git commands for branch, repository URL, upstream divergence, and working-tree status. Git results can be cached for up to 10 seconds. Codex renders the returned colors and handles links and task-panel actions.
- [`config.toml`](../examples/statusline/config.toml) registers the server and selects the footer fields. The main TUI sends its snapshot to the provider over local stdio. When the weekly field is enabled and a Codex quota snapshot lacks a saved-reset summary, the provider also runs `codex app-server` from its `PATH` and makes the read-only `account/rateLimits/read` request. That process uses its inherited Codex profile and network settings to read the account's quota information. The provider gives the read up to eight seconds in the background and refreshes the summary every five minutes. A confirmed reset through the patched CLI also changes a local signal in that Codex home. Providers sharing the home refresh on the next footer request and hide the cached allowance while the query runs. The signal contains only a generation value. Each provider obtains the actual allowance through its own account request.

## Active Git project

When Codex works across repositories from a shared workspace, the footer's project link, branch, and Git status follow whichever repository it worked in last. A completed file change, a source read or search with a structured path, or a successful command in a repository can switch the footer. Reading agent instructions keeps the current project. Work in the session's working directory returns the footer to that directory. The working directory also provides the fallback before any project activity and when the selected checkout is unavailable.

The formatter reads completed tool events from the visible thread's local session log under `CODEX_HOME` (defaults to `~/.codex`). It reads up to 2 MiB from the end on a cold lookup and checks appended records as the log grows. The formatter uses local Git to resolve the selected path. Log contents stay local. Remote workspaces with no accessible local session log use the working-directory fallback.

Set `CODEX_STATUSLINE_ACTIVE_PROJECT=0` to always use the session's working directory. To ignore activity under specific directories, set `CODEX_STATUSLINE_PROJECT_EXCLUDES` to absolute paths separated by the system path separator. Forward either variable in the MCP server's `env_vars` when you use it.

The [Spotlight capture](screenshots.md#active-git-project) shows a session following work from Alpha to Beta.

## Configuration and refresh

1. Use the Codex build with this patch series applied. Have Python 3 available for the provider and Git available for repository fields.
2. Keep the provider and formatter in the same directory. Merge the example TOML into your Codex config and replace the example Python-script path with the absolute path on your machine. Keep the server name `personal_statusline` to receive the goal objective from the local TUI.
3. Pass `CODEX_HOME` in the MCP server's `env_vars` when you use a custom Codex home. Ensure the provider's `PATH` resolves the intended Codex installation and that its environment selects the intended account. If the account request requires a proxy, forward the necessary variables with the MCP server's `env_vars` setting.
4. Restart Codex to load the provider configuration. Once the server is running, edits to `statusline.sh` take effect at the next footer refresh. Changes to `statusline-provider.py` require restarting the provider, for example by restarting Codex.

The Spotlight capture runs the Codex TUI and formatter in an isolated terminal with synthetic session, quota, and Git inputs. The other gallery captures illustrate the patches using the status-line configuration available when those images were made.

## Read timeouts and recovery

The Codex TUI gives the MCP request up to five seconds. During retry
backoff the last successfully rendered footer stays visible. Codex
discards late replies, attempts up to two retries, and falls back to the
built-in footer if the provider remains unavailable. The adapter's 650 ms
formatter budget applies separately to the shell script.

[Retry behavior and regression check](patches.md#20-recover-the-status-line-after-a-slow-mcp-read)

## Platform support

The published build recipe and runtime checks cover Linux x86-64. The
formatter uses `/bin/sh`, `/dev/fd/3`, and Python at
`/usr/bin/python3`. Git is needed for repository fields.

On macOS, check that the interpreter exists at that path or update the
formatter to use an installed Python 3. Native macOS runtime checks are
pending.

On native Windows, use the built-in Codex status line. This example starts a
POSIX shell, and its optional saved-reset query waits on a subprocess pipe
using a selector. Windows selectors support sockets and cannot wait on that
pipe. A native Windows 11 check confirmed both limits. A native port needs a
renderer launcher and a pipe reader that work on Windows.

The notification session bridge compiles on Linux only and requires a
Kitty Unix control socket. The task panel and status-line rendering are
independent of that bridge. File links with an editor position use the
`code` command from `PATH`. Local click targets accept hostless file
URLs and exclude UNC share URLs with a host.

Run the saved-reset refresh regressions with `python3 examples/statusline/test_statusline_provider.py`.
