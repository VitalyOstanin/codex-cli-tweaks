# Personal multiline status line

## Contents

- [Spotlight](#spotlight)
- [Field reference](#field-reference)
- [Components and data flow](#components-and-data-flow)
- [Configuration and refresh](#configuration-and-refresh)

## Spotlight

![Fictional personal status line with Spotlight captions for the session, goal, quotas, Git, tasks, model, and version](screenshots/10-personal-statusline-fields.png)

The session and goal appear first. A long goal can use the space after the session title and one additional row. If it exceeds that space, an ellipsis marks the overflow. The last row groups context, quotas, and Git on the left and right-aligns tasks, model, and version when space permits. Compact layouts shorten values or hide fields to fit. The [gallery](screenshots.md#10-multiline-status-line) includes short and long goals.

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
| 9 | `5h:` | The share of the five-hour quota used, when the account reports this window. Parentheses show elapsed percentage, time remaining, and reset time. |
| 10 | Project | The session working directory's name. Ctrl+Click opens a recognized GitHub, GitLab, or Gitea repository web URL. SSH remotes on recognized hosts can also produce web links. |
| 11 | Git branch | The branch checked out in the session working directory. |
| 12 | Git changes | Lines added and removed in commits between the merge base with the default branch and HEAD. The remote default branch is preferred, with local main or master as a fallback. |
| 13 | Tasks | Completed plan items over total items, or `No tasks` when the plan is empty. The indicator can toggle the task panel. |
| 14 | Model and reasoning | The model, its reasoning effort, and its service tier when present. GPT-6.2-Sol is green and Astra is red. |
| 15 | Version | The running Codex CLI version. |

## Components and data flow

- [`statusline-provider.py`](../examples/statusline/statusline-provider.py) is a local MCP server over standard input and output. Codex calls its status-line resource with a snapshot of the visible session, goal, width, model, context, quotas, and plan counts. The server starts the neighboring shell script for every resource read, passes the snapshot as JSON on standard input, and returns the display tree from the script's standard output. The renderer gets up to 650 ms. If it fails, the server can reuse the last valid tree for the same session.
- [`statusline.sh`](../examples/statusline/statusline.sh) formats that snapshot. It uses Python 3 and local Git commands for branch, repository URL, and change counts. Git results can be cached for up to 10 seconds. Codex renders the returned colors and handles links and task-panel actions.
- [`config.toml`](../examples/statusline/config.toml) registers the server and selects the footer fields. The supplied provider exchanges the snapshot locally over stdio.

## Configuration and refresh

1. Use the Codex build with this patch series applied. Have Python 3 available for the provider and Git available for repository fields.
2. Keep the provider and formatter in the same directory. Merge the example TOML into your Codex config and replace the example Python-script path with the absolute path on your machine.
3. Restart Codex to load the provider configuration. Once the server is running, edits to `statusline.sh` take effect at the next footer refresh. Changes to `statusline-provider.py` require restarting the provider, for example by restarting Codex.

The Spotlight capture runs the real Codex TUI and formatter in an isolated terminal with synthetic session, quota, and Git inputs.
