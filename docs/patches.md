# Patch guide

## Contents

- [01 Wrapped local links](#01-wrapped-local-links)
- [02 Line scrolling and reasoning shortcuts](#02-line-scrolling-and-reasoning-shortcuts)
- [03 Session title search](#03-session-title-search)
- [04 Goal shortcuts](#04-goal-shortcuts)
- [05 Retry status](#05-retry-status)
- [06 Notification session routing](#06-notification-session-routing)
- [07 Persist the latest plan](#07-persist-the-latest-plan)
- [08 Task progress metadata](#08-task-progress-metadata)
- [09 Task counts in the MCP snapshot](#09-task-counts-in-the-mcp-snapshot)
- [10 Multiline status line](#10-multiline-status-line)
- [11 Ctrl+Click on status-line links](#11-ctrlclick-on-status-line-links)
- [12 Task panel](#12-task-panel)
- [13 Empty task feedback](#13-empty-task-feedback)
- [14 Align task numbers](#14-align-task-numbers)
- [15 Guide wrapped task details](#15-guide-wrapped-task-details)
- [16 Highlight the task counter on hover](#16-highlight-the-task-counter-on-hover)
- [17 Restore plans after compaction](#17-restore-plans-after-compaction)
- [18 Compact and continue](#18-compact-and-continue)
- [19 Refresh the saved reset indicator after redemption](#19-refresh-the-saved-reset-indicator-after-redemption)
- [20 Recover the status line after a slow MCP read](#20-recover-the-status-line-after-a-slow-mcp-read)
- [21 Show server overload in the status line](#21-show-server-overload-in-the-status-line)
- [22 Open local Word documents](#22-open-local-word-documents)
- [23 Select text in the task panel](#23-select-text-in-the-task-panel)
- [24 Continue after a background command](#24-continue-after-a-background-command)
- [25 Manage background commands](#25-manage-background-commands)
- [26 Open the background command panel](#26-open-the-background-command-panel)
- [27 External link handler](#27-external-link-handler)
- [28 Goal graph checkpoints](#28-goal-graph-checkpoints)
- [29 Automatic work budgets](#29-automatic-work-budgets)
- [30 Live CAT task panel](#30-live-cat-task-panel)
- [31 Automatic CAT journals for new and existing sessions](#31-automatic-cat-journals-for-new-and-existing-sessions)
- [32 Resume the lead after a worker report](#32-resume-the-lead-after-a-worker-report)
- [33 Give workers a rolling budget and show refusals in Tasks](#33-give-workers-a-rolling-budget-and-show-refusals-in-tasks)
- [Translating task progress labels](#translating-task-progress-labels)

Apply the patches in the order listed in [the patch series](../patches/series). Screenshots show the combined build. Each acceptance check explains how to exercise the corresponding behavior.

## 01 Wrapped local links

All visible portions of a wrapped Markdown link resolve to the original destination. Local HTML links preserve fragments such as `#details` and `#L12`. Editor links preserve line and column. On Windows, the editor launcher uses the same `PATH` and `PATHEXT` lookup as the external editor, including installations that expose `code.cmd`.

**Acceptance check** — Check plain HTML links, HTML fragments (including `#L12`), and source links with an explicit line and column at 52 and 180 columns. Ctrl+Click each visible row and compare the captured browser or editor destination.

[Screenshot](screenshots.md#01-wrapped-local-links)

## 02 Line scrolling and reasoning shortcuts

Shift+Up and Shift+Down scroll the full-screen chat by one visible row per press or repeat event. The composer stays fixed. Alt+Period increases reasoning effort and Alt+Comma decreases it.

**Acceptance check** — In a long chat, type a draft and exercise Shift+Up and Shift+Down, including key repeats. Check the row displacement and the draft position. Use a model with multiple effort levels and verify Alt+Period and Alt+Comma in the status line.

[Screenshots](screenshots.md#02-line-scrolling-and-reasoning-shortcuts)

## 03 Session title search

Agents, Resume, and Fork use fuzzy matching on session titles. Working-directory matches alone do not select a session.

**Acceptance check** — Create two sessions in the same directory. Enter a fuzzy query for one title and check that only its session matches in all three pickers.

[Screenshot](screenshots.md#03-session-title-search)

## 04 Goal shortcuts

The /gr command resumes a paused goal and /gc clears the current goal. Both use the same commands as their full-length equivalents.

**Acceptance check** — Pause a sample goal, resume it with /gr, then clear it with /gc. Repeat /gc with no active goal.

[Screenshot](screenshots.md#04-goal-shortcuts)

## 05 Retry status

The TUI shows the retry attempt, the reason and HTTP code when available, and the wait before the next request. The first automatic WebSocket retry is included.

**Acceptance check** — Use a local fixture that sends HTTP 429 with Retry-After. Check that the first attempt and delay appear before another request is sent.

[Screenshot](screenshots.md#05-retry-status)

## 06 Notification session routing

A local notification hook can ask the TUI to open a target session through
its local endpoint. The bridge is available on Linux and requires Kitty with
a Unix control socket. On macOS and Windows, this patch leaves native
notification handling in place.

**Acceptance check** — Start in one sample conversation. Leave one local endpoint connection waiting for input and use a second connection to open another session. Check that the session changes in the same window and its current-session record is published while the first connection is still open.

[Screenshot](screenshots.md#06-notification-session-routing)

## 07 Persist the latest plan

The latest successful plan update is stored with the session and restored when resuming or forking. The app server can also recover plans from older history with a matching successful tool call and result. An empty plan clears an earlier plan.

**Acceptance check** — Publish a two-step plan, close the TUI, and reopen the same session. Check the restored counters and states. With a legacy history fixture, compare the turns and the latest plan returned by `thread/read` before and after removing the stored plan snapshot. Clear the plan and repeat.

[Screenshot](screenshots.md#07-persist-the-latest-plan)

## 08 Task progress metadata

A plan item can publish elapsed time, a remaining-time estimate, a percentage, and descriptions of work in progress and remaining work. Its stable ID preserves timing across text changes.

**Acceptance check** — Update the same in-progress item twice with a stable ID. Check that elapsed time continues and the new estimate replaces the previous one.

[Screenshot](screenshots.md#08-task-progress-metadata)

## 09 Task counts in the MCP snapshot

The TUI includes the completed and total counts in the status-line snapshot delivered to the MCP provider.

**Acceptance check** — Connect a provider that displays the counts it receives. Publish a two-step plan with one completed step, then clear the plan.

[Screenshot](screenshots.md#09-task-counts-in-the-mcp-snapshot)

## 10 Multiline status line

The TUI snapshot supplies width and goal data. The example provider groups session and goal above the resource fields. A long goal may occupy one additional line while the resource row stays below it.

**Acceptance check** — Load the example provider with sample session, goal, quota, and project data. Compare a short goal with a long goal and check that the final resource row retains its role.

[Personal status-line guide](statusline.md) and [screenshots](screenshots.md#10-multiline-status-line).

## 11 Ctrl+Click on status-line links

Ctrl+Click opens a URL from a status-line provider link, such as a project repository link. A plain click leaves the destination closed.

**Acceptance check** — Give the status line a synthetic URL and intercept browser launches. Check that Ctrl+Click produces one open request.

[Screenshot](screenshots.md#11-ctrlclick-on-status-line-links)

## 12 Task panel

Alt+T or a click on the task count toggles the current plan. A configured binding appears in the header. The panel supports scrolling and can be toggled while a turn is running. The estimated finish time uses your local clock. A later day also shows the date.

**Acceptance check** — Start a synthetic turn with a plan. Toggle the panel by key and by clicking the counter. Verify that the draft and navigation outside the panel remain usable. Set the test process time zone to a non-UTC zone and check that ETA shows the expected local clock time without a zone suffix.

[Screenshot](screenshots.md#12-task-panel)

## 13 Empty task feedback

When the plan is empty, the status line displays No tasks. Alt+T briefly highlights the label.

**Acceptance check** — Start without a plan, press Alt+T, and check that the highlight disappears after about one second. Repeat after clearing a populated plan.

[Screenshot](screenshots.md#13-empty-task-feedback)

## 14 Align task numbers

The task panel right-aligns top-level numbers in a three-column field. Dotted numbers identify subtasks. Each level starts two columns farther right than its parent, so `7.20` starts two columns after `7` and `7.20.1` starts four columns after `7`. Write numbered steps as `7.20. Compare checksums`, with a period and a space before the title. A wrapped subtask title continues under its own text.

**Acceptance check** — At 52 and 134 columns, open a plan with `7`, `7.20`, `7.20.1`, `17`, `17.12`, `17.12.3`, and `123`. Check the first-digit offsets for both branches and the shared period column for the top-level numbers. In the narrow panel, check that the long subtask title wraps at its own text column.

[Screenshot](screenshots.md#14-align-task-numbers)

## 15 Guide wrapped task details

A vertical guide groups elapsed time, progress estimates, current work, and the next step under the active task. The guide stays visible on wrapped detail rows and ends before the next task title.

**Acceptance check** — Open a plan with a long progress update at 52 and 134 columns. Verify that the guide follows every visible detail row, including wrapped rows, and stops before the next task. Scroll through a wrapped detail to confirm it stays aligned.

[Screenshot](screenshots.md#15-guide-wrapped-task-details)

## 16 Highlight the task counter on hover

In the default and custom status lines, move the pointer over the task counter. Its foreground changes with the terminal palette, indicating that a click opens or closes the task panel. Move the pointer away to restore the usual color. The custom status line's `No tasks` label keeps its usual appearance on hover. The short feedback after pressing Alt+T with an empty list still works.

**Acceptance check** — In wide and narrow terminal layouts, move the pointer onto the counter, across it, and onto the cell just outside it. Check that the entire counter highlights while pointed at and that clicking it toggles the panel. Clear the plan and repeat the hover check over `No tasks` in the custom footer.

[Screenshots](screenshots.md#16-highlight-the-task-counter-on-hover)

## 17 Restore plans after compaction

Reopening a session through `/resume` restores the latest saved plan even when its update predates the most recent compaction. The task counter and panel are available before the next model turn. A saved empty plan keeps the list empty.

**Acceptance check** — Set a plan with active and completed tasks, compact the conversation, exit Codex, then reopen the session from the `/resume` picker. Check the task count and active task in the panel before sending another prompt. Clear the plan and repeat to check `No tasks`.

[Screenshot](screenshots.md#17-restore-plans-after-compaction)

## 18 Compact and continue

Use `/cc` in the Codex TUI to pause work at the next safe step, save a
handoff, compact the conversation, and resume automatically. The main
screen confirms the pause request while the model or tool is still
running. Codex preserves the result of the current step and prepares the
handoff before asking the model for another ordinary work step. If
Codex rejects the command, it displays the reason.

During preparation, the model uses the session's tools and permissions
to save and verify outstanding findings and next steps in project notes.
Codex waits for confirmation from the model before requesting compaction.
If the notes already describe the current state, the model verifies them
and reports the handoff. A preparation or compaction error stops the
cycle. You can also cancel it. Use `/compact` for standalone compaction.

To send the command from another terminal or session:

```bash
codex queue --thread <session-uuid> --message /cc
```

The app server that owns the session accepts the command before ordinary
queued messages, even while the model is working. If an embedded TUI and the
sender are in separate processes, they must use the same Codex profile and
the same patch. The embedded server checks the shared queue for changes
every ten seconds. Add `--resume` to ask the local daemon to load a closed
session. The queue receipt confirms storage. Check the conversation for the
saved handoff, the completed compaction, and the subsequent model response.

**Acceptance check** — Keep a model response open on a local Responses
fixture and send `/cc`. Check the main screen for acceptance before releasing
the response. Repeat with a running tool. The next model request must
prepare the handoff using the completed tool result, before any follow-up
on the original task. A duplicate request reports the reason for rejection
while the accepted request stays pending. Verify that compaction receives
the original result and starts after the preparation tool writes and
verifies the handoff file.
Check that the next request resumes from the compacted history. Run this
through the TUI and the external queue. Repeat with failed preparation and
failed compaction to confirm that each failure stops the sequence.

[See the immediate confirmation and completed cycle in the screenshot gallery.](screenshots.md#18-compact-and-continue)

## 19 Refresh the saved reset indicator after redemption

When the app server confirms a reset redeemed through `/usage`, it
atomically changes a local signal in the Codex home. Each personal
status-line provider using that Codex home detects the change on its next
footer render and makes its own read-only quota request. The signal
contains no account or credit details. A previous allowance is hidden
while the provider refreshes it. The five-minute fallback continues to
cover redemptions made outside this patched CLI.

**Acceptance check** — Open two clients using the same Codex home against
an isolated account fixture with one saved reset. Redeem it through
`/usage` in one client. Both footers should hide the saved-reset label
without a new model turn or a client restart. A failed redemption should
leave the signal unchanged.

[Provider setup and regression tests](statusline.md) and [before-and-after screenshots](screenshots.md#19-refresh-after-a-saved-reset).

## 20 Recover the status line after a slow MCP read

Codex 0.177.3 includes the read retry mechanism from
[upstream #65580](https://github.com/openai/codex/pull/65580). Each read
has up to five seconds. Codex keeps the last footer visible while retrying,
ignores late replies, and waits for a previous read to finish before trying
again. On a persistent read failure, this patch switches to the configured
built-in footer and records the failure. Reselect the MCP provider in
/statusline to start it again.

**Acceptance check** — Use a synthetic local MCP provider and verify that
the previous footer remains during a delayed read, the next successful
reply renders automatically, and a hung provider does not accumulate
requests. On Linux, run these checks with Kitty and Xvfb:

```sh
xvfb-run -a python3 examples/statusline/test_statusline_recovery_tui.py /path/to/codex recover
xvfb-run -a python3 examples/statusline/test_statusline_recovery_tui.py /path/to/codex fallback
```

[Before and after the retry](screenshots.md#20-recover-the-status-line-after-a-slow-mcp-read)

## 21 Show server overload in the status line

When Codex retries server overload, the patched app server preserves the
`ServerOverloaded` error type in its notification. The TUI sends the active
retry number and optional limit to the MCP provider as `thread.overload_retry`.
The example formatter displays red `Overloaded 1/5` on the final row, just
before the task indicator. It clears when the response resumes or the turn
ends. Generic rate-limit responses do not trigger this overload indicator.
For daemon-backed sessions, run the matching patched app server for reliable
overload notifications.

**Acceptance check** — With the example footer and a local Responses fixture,
return two `server_is_overloaded` errors with retry delays and then a successful
response. Check `Overloaded 1/5` and `Overloaded 2/5` next to `No tasks` at 52 and
134 columns, then check that the warning clears. Repeat with a regular HTTP
429 and verify that the overload label stays hidden. Press Escape during an
overload retry and check that the label clears when the turn is interrupted.
Switch to a different conversation during a retry and confirm that the
destination conversation does not display the retry.

The [formatter tests](../examples/statusline/test_statusline_overload.py) cover
placement, styling, a wrapped goal, and missing limits.

## 22 Open local Word documents

Ctrl+Click a local `.docx` Markdown link in the transcript or transcript
pager to open the document in the system's default application. The
extension match ignores case. The launcher passes the full path to
`xdg-open` on Linux, `open` on macOS, or the Windows shell's native
open operation. Source links with a line and column continue to use
the editor, and local HTML links still preserve their browser anchors.

**Acceptance check** — Open a local document link such as
`sample-review.docx` and another such as `review draft.DOCX` in the
full-screen TUI with Ctrl+Click. Verify that both complete paths reach
the system handler. Ctrl+Click a source link with `:12:3` and verify
that the editor receives both coordinates.

[Screenshot](screenshots.md#22-open-local-word-documents)

## Translating task progress labels

Codex 0.174.0 has no shared TUI translation catalog. The task panel uses English progress labels by default. To override them, copy
[the example JSON](../examples/task-progress-labels.json), translate its values, and
set `CODEX_TASK_PROGRESS_LABELS` to the file when launching Codex. The process
loads the file on first use. Restart Codex after editing the translations.
Keys you omit use their English values. An unreadable or invalid file uses
the English defaults.

## 23 Select text in the task panel

Drag with the left mouse button to select task titles or details. The panel uses Codex's standard selection and clipboard settings. With Copy on select enabled, releasing the mouse button copies the highlighted text.

**Acceptance check** — Open a plan with active-task details and enough items to scroll. Verify that a single click leaves the clipboard intact, then drag across a title and across the Now and Next rows. Check both clipboard results. Scroll to the bottom and back. Close and reopen the panel with Alt+T and the footer counter. Repeat with the built-in footer and with a status-line provider.

[Screenshot](screenshots.md#23-select-text-in-the-task-panel)

## 24 Continue after a background command

Ask Codex to run a command in the background and continue when it exits.
The TUI's `exec_command` tool can set `wake_on_exit: true` for that command.
If it yields a terminal session ID and later exits, Codex starts a follow-up
in the same session with the exit code and elapsed duration. While another
turn is active, the result waits for an idle session. The model does not
need to poll the command. Ordinary invocations and calls that return their
final result directly continue to work as before. Reading the final result
with `write_stdin` before the completion event suppresses the follow-up.

When exiting with background commands in the displayed session, choose
**Keep working** to stay or **Stop commands and quit** to stop the listed
commands. The TUI waits for the executor to confirm the stop. If it cannot
confirm the stop, the TUI stays open and reports the error. A cancelled
command does not start a follow-up. On Linux, the sandbox supervisor
also follows the lifetime of its bubblewrap launcher so the isolated
workload stops when the launcher exits.

The patch changes both the TUI and the app server. An embedded TUI uses
both components from the patched binary. When the TUI connects to a
separately managed server, run the matching patched app server as well.

**Acceptance check** — Request continuation after a command that sleeps
briefly and exits with code 7. Let the starting turn finish and look for a
follow-up in the same conversation without sending another message.
Repeat while another turn is active. Then start a longer command, request
exit, and choose **Keep working**. Request exit again and confirm that
the TUI closes only after the process stops. Check that the stopped
command does not start a follow-up and a command in another session on the
same server keeps running.

[Screenshots](screenshots.md#24-continue-after-a-background-command)

## 25 Manage background commands

Ask Codex to list, inspect, or stop a background command in the current
conversation. The model uses the `background_command` tool and the
`session_id` returned by `exec_command`.

- `list` reports running commands and up to 32 recent completions retained
  in memory for the conversation.
- `read` reports state, elapsed time, the exit code when available, and a
  bounded tail of output. Reading leaves any pending follow-up in place.
- `set_wake` changes whether a running command starts a follow-up when it exits.
- `stop` stops a running command and suppresses its follow-up. For a recently
  completed command, it suppresses a pending follow-up and reports
  `already_completed`.

**Acceptance check** — Start a background check, list it, and inspect its
output. Enable the follow-up, then disable it and inspect the state again.
Let the command finish and check that its exit code remains available.
Start a second command, stop it, and confirm that it produces no follow-up.
A command from another conversation on the same server should be unavailable.

[Screenshot](screenshots.md#25-manage-background-commands)

## 26 Open the background command panel

Click **Background N** in the footer to open or close the panel while
commands are running. In a narrow terminal the counter may read **BG N**.
The panel shows each command, elapsed time, and whether it will start a
follow-up on exit. Scroll inside the panel when more than six commands
are running. The counter and panel disappear when the final command ends.

The counter works with the built-in footer and with a status-line provider.
A TUI using a separate app server should use the matching patched binary
on that server to receive elapsed time and the follow-up setting.

**Acceptance check** — Start two commands with different follow-up settings.
Open and close the panel from the footer during an active turn. Verify both
settings and elapsed time. Start at least seven commands and scroll down
and back up. Finish the commands and confirm that the counter disappears.

[Screenshot](screenshots.md#26-open-the-background-command-panel)

## Route KTalk links outside the TUI

The optional Linux [link dispatcher](../examples/codex-open-link)
can be set as `BROWSER` in the Codex launcher. It rewrites HTTPS
links on KTalk domains to `ktalk://` and passes the result as one
argument to `xdg-open`. Other destinations go to the system opener
unchanged. Set `CODEX_PREVIOUS_BROWSER` to the launcher's previous
`BROWSER` value if needed. The dispatcher removes its own `BROWSER`
override before calling the system opener. Updating the rewrite rule
requires editing the script only.

The same dispatcher opens canonical private Telegram message URLs, such as
`https://t.me/c/12345/67`, through the desktop association for
`tg://privatepost?channel=12345&post=67`. It matches the exact host and path.
Other Telegram URL formats follow normal system routing.

**Acceptance check** — Set the dispatcher as `BROWSER` in an isolated
session and stub `xdg-open` on PATH. Ctrl-click a synthetic KTalk HTTPS
link, then an ordinary HTTPS link. Verify the original path, query and
fragment are preserved for both, and that only the KTalk link changes
scheme.

## 27 External link handler

Set `CODEX_LINK_HANDLER` in the Codex TUI process environment to enable
an external opener. The value is an executable name on PATH or the
path to one executable. The TUI supplies the URI as its only argument.
It starts the executable directly and reports launch errors and nonzero
exit status alongside the target in the transcript. Displaying a link
does not run the opener.

For Linux system associations, launch the TUI with:

```sh
CODEX_LINK_HANDLER=xdg-open codex
```

For address-specific rules, set `CODEX_LINK_HANDLER` to an executable
script. The [example dispatcher](../examples/codex-open-link) sends
HTTPS KTalk meeting links to the desktop client and passes other URIs
to the system opener. Set only `CODEX_LINK_HANDLER` to use the dispatcher
with this patch. The dispatcher preserves the existing `BROWSER` value
unless it was invoked as that browser. Edit the script or a system
association to change routing on the next click in the same TUI. Restart
the TUI to select a different handler executable.

The handler receives explicit Markdown URI targets, bare URLs with an
authority separator, and trusted local file links that were opened
externally. For an opaque URI, use an explicit link such as
`[Email review](mailto:review@example.test)`. Inline script and data
URLs are excluded. Session links continue to navigate inside Codex.
Source links with a line or column continue to use the editor. Without
the environment variable, the existing browser and file routing are
used.

The configured executable runs on the machine hosting the TUI process.
With a local TUI and a remote app-server, this is the local machine. With
a TUI launched through SSH, this is the SSH host and its desktop session
if one is available. To use the client desktop from an SSH terminal,
use a client-side terminal link action or provide a separately configured
bridge. Codex launches the handler when the TUI receives the Ctrl-click.
The click path was verified in an isolated Kitty session.

**Acceptance check** — Use an isolated TUI with a recording executable.
Activate named HTTPS, meeting, email and custom-scheme links and a bare
URL. Check the exact argument count and URI. Change a rule and click
again in the same process. Exercise an unregistered scheme using a
nonzero exit status, an internal session link, and a local file and
editor position.

[Screenshot](screenshots.md#27-external-link-handler)

## 28 Goal graph checkpoints

For a unified [CAT](https://github.com/VitalyOstanin/coding-agent-tweaks) journal,
use [cat_checkpoint.py](../examples/goal-graph/cat_checkpoint.py) with a staged
adapter supporting the snapshot request and Node.js 26. Start with a new paused
goal and a private journal directory. Set CAT_NODE and CAT_CODEX_HELPER to the
absolute executable and staged server.ts paths. Test with synthetic data first.

```sh
python3 examples/goal-graph/probe.py "$CODEX_BINARY" cat wait
python3 examples/goal-graph/cat_checkpoint.py "$CODEX_HOME" "$CAT_NODE" "$CAT_CODEX_HELPER" "$CAT_HISTORY_DIR" "$CAT_WORKSPACE" "$THREAD" "$NATIVE" --bind
```

Bind creates the root or revises its objective. Use the CAT journal to define
children, outcomes and acceptance checks. Repeat the second command without
`--bind` after edits while paused. Check the revision and selected ID before
resuming. A competing group on the same binding blocks publication even after
expiry. Keep the goal paused on any error. This is a manual checkpoint, with
no live synchronization, tool interception or automatic import of older plans.
To roll back, pause the goal, move the new checkpoint out of the graph directory
and restore any saved original file before resuming the previous scheduler.
Keep the journal for reconciliation.

A local scheduler can tell the goal extension which task is ready after a
restart. The scheduler owns dependencies and the full plan. The server
adds the group, revision, member IDs and next ID to the automatic turn
context. The agent must reconcile the full ledger and update the visible
plan. The snapshot grants no permissions and contains no task descriptions.

Use the same patched server as the CLI. With a single trusted writer,
pass [publish.py](../examples/goal-graph/publish.py) the SQLite directory,
canonical thread ID, native goal ID, exact objective and a fresh JSON file.
Read the IDs and objective from the matching row in the local
`thread_goals` table of `goals_1.sqlite`. Keep that database private.
Use the Python function directly for sensitive objectives to avoid shell
history. Publish after each change and before resuming. Example input for
a scheduler that has already verified the first task:

```json
{"goal":"demo","revision":2,"members":["1","2"],"state":"ready",
 "selected":"2","ready":["2"],"waiting":{},"reconcile":{}}
```

A nonempty reconcile map suspends automatic work. For waiting or verify
use a null selection and an empty ready list. Waiting suppresses automatic
turns. Verification asks the agent to check the result. Updating the file
does not wake an idle thread. Resume the goal after resolving a hold.
Snapshots expire after one hour. Refresh before expiry. Invalid or expired
snapshots prevent automatic continuation for that binding. A different
native goal ignores the old binding.

For automatic binding, store the exact goal text in the group's first
task as `nativeObjective`. On each checkpoint use this sequence in the
scheduler, with the current session's own thread ID and a validated plan.

```python
def save_graph(home, thread, first_task, plan):
    from publish import publish, resolve_binding
    binding = resolve_binding(home, thread, first_task)
    publish(home, thread, binding["native"], binding["objective"], plan)
    first_task["nativeBinding"] = binding
```

Persist the updated first task with the plan. A different thread, changed
objective or replacement goal with the same text requires a fresh group.
Only active and paused goals accept publication. A paused goal stays paused.

On an automatic turn, an overload, connection failure or dropped stream
can trigger up to two extra attempts per checkpoint revision. Connection
errors qualify only without a status or with HTTP 502 through 504. Exhausted
transport attempts qualify only with those HTTP codes. A stream that closes
before `response.completed` qualifies by its exact internal error detail,
even when the public error category is `other`. An unknown error alone
does not qualify. Delays are two and
eight seconds. Each attempt requires an unchanged ready snapshot, an active
goal, available budget and no recorded activity or tool dispatch. Keep the
exclusive retry markers in `goal-graph` across restarts. Refreshing the
expiry alone does not replenish attempts. Advance the revision only when
the plan changes. Persistent errors still block the goal. The server never
resumes an already paused or blocked goal. To opt out, pause the goal
and remove only its thread JSON file. The budget checks in patch 29 still apply.

Run `python3 -B examples/goal-graph/probe.py /absolute/path/to/codex`
with a local loopback port available. The probe starts an isolated server,
disables transport retries and compares request counts after overload,
pause, pending reconciliation, expiry and a dropped stream. It also checks
that an unknown error stops the goal and that a successful `printf` tool
call followed by overload does not repeat. It uses no account credentials.

## 29 Automatic work budgets

Patch 33 replaces the worker admission rules below in the full series.

A goal can resume on its own after a turn ends. To keep unattended work
within a predictable budget, the server checks the following before a goal
continuation or a child turn and again before each sampling attempt.

- Both Codex usage windows must report less than 90% used, with distinct
  durations and future reset times. A failed quota lookup, an expired window
  or a provider without Codex subscription data stops automatic work.
- The active goal must still match and have used fewer than 200,000 tokens.
  A smaller explicit goal budget takes precedence. Retries reuse the same
  goal counter. Changing the graph revision does not reset that counter.
- A child needs an active parent goal and less than 30,000 accumulated
  uncached input and output tokens. A file lock under `CODEX_HOME` allows
  one active child turn per profile. Separate homes have separate locks.

To override the defaults, create a regular file named
`automation-budget.conf` in `CODEX_HOME` alongside the goal database.
Use one positive decimal integer per key. Omitted keys keep their defaults.
For example, to stop sooner on the weekly window and reduce child usage, use

```ini
short_percent=90
weekly_percent=85
goal_tokens=200000
agent_tokens=20000
```

Percentages range from 1 to 100. Reaching either threshold stops admission.
The server rereads the file before sampling. Remove the file to restore the
defaults. Empty files, duplicate or unknown keys, invalid values and files
over 4096 bytes block automation. The single child slot remains fixed.
Child usage is recorded against the parent goal after each usage report,
even if the parent is idle. A shared baseline prevents counting it again
when the parent resumes.

These checks control admission. Usage arrives after a response, so a request
already in flight can cross a threshold. The guard does not cap billing or
coordinate separate profiles. A direct prompt in the main thread bypasses
these automation checks and remains subject to the provider's own limits.

Run the [loopback probe](../examples/goal-graph/probe.py) as described in
[patch 28](#28-goal-graph-checkpoints). It uses synthetic account data.
Check that a missing or expired window, either window at 90%, and exhausted
goal budgets each produce zero automatic model requests. A quota change
after overload must prevent the next attempt. The manual case must complete
one direct request even when automatic work is denied.

## 30 Live CAT task panel

[Patch 30](../patches/0030-cat-task-panel.patch) lets one local conversation
display its unified task tree in the existing Tasks panel. Use Alt+T or click
the task count. The root uses its journal label and child rows keep their IDs.
A paused session can display completed and pending tasks without starting a turn.

Use a private Node.js 26 runtime and an existing [CAT](https://github.com/VitalyOstanin/coding-agent-tweaks) journal bound to the same conversation and native goal.
The local goal checkpoint must match the thread, goal ID, objective and revision. Set the following variables for the
local TUI only. Use trusted absolute paths outside writable project directories.
The runtime directory contains the staged opencode and codex directories.

```sh
export CAT_NODE CAT_HISTORY_DIR CAT_WORKSPACE
export CAT_PANEL_RUNTIME="$RUNTIME"
export CAT_PANEL_HELPER="$EXAMPLES/goal-graph/cat_panel.mjs"
export CAT_PANEL_THREAD="$THREAD"
codex resume "$THREAD"
```

The [reader](../examples/goal-graph/cat_panel.mjs) opens both databases
read-only and checks the session, native goal, objective and revision once
per second. An expired checkpoint can identify the branch for display.
Reading it never extends the execution lease. The journal owns the displayed
plan while connected. Native updates are retained for fallback. On a changed
binding, a revision below the checkpoint or the last observed revision,
or five seconds without a response, the TUI returns to its native plan.
Reopen the session to reconnect. Unset CAT_PANEL_THREAD to disable the reader.
No server restart is required. This channel does not import native plan edits
into the journal or schedule work.

Run the [isolated check](../examples/goal-graph/test_panel.py) with
`python3 examples/goal-graph/test_panel.py "$CAT_NODE" "$CAT_PANEL_RUNTIME"`.
It appends nested tasks in a temporary journal, reopens it and checks that
a changed goal or stale revision stops the reader.

## 31 Automatic CAT journals for new and existing sessions

[Patch 31](../patches/0031-auto-cat-journal.patch) selects a local journal
after the TUI learns the conversation ID. Starting Codex still opens the
normal interface. Creating a conversation opens a new journal. Selecting
an older conversation with `/resume` imports the latest available native
plan on first use. Reopening it keeps the journal's newer snapshot, including
an explicitly cleared plan. The helper does not scan other conversations.

Use the staged runtime from [patch 30](#30-live-cat-task-panel) with the
[automatic reader and writer](../examples/goal-graph/cat_auto.mjs).
Choose a separate private history directory for each local profile.
Use trusted absolute paths for the runtime, helper and Node.js 26 executable.

```sh
unset CAT_PANEL_THREAD
export CAT_PANEL_AUTO=1 CAT_NODE CAT_WORKSPACE CAT_PANEL_RUNTIME
export CAT_PANEL_HELPER="$EXAMPLES/goal-graph/cat_auto.mjs"
export CAT_HISTORY_DIR="${CODEX_HOME:-$HOME/.codex}/cat-history"
mkdir -m 700 -p "$CAT_HISTORY_DIR"
codex
```

The optional file `$CAT_HISTORY_DIR/<thread>.source` associates one existing
task list with one conversation. Only the owner may read or write this file
(mode 0600). Its JSON fields are `thread`, `workspace`, `home` (the canonical
Codex home) and `path` (an absolute path to the owner's task list). Each
entry needs a unique string ID in `id`, a `subject` and a `status`.
Dependencies in `blockedBy` must resolve within that list. With no native
plan, the first import uses the unfinished entries. With no mapping, only
fields supplied by the native plan are available.

Live `update_plan` notifications append CAT `planSnapshot` events. Each
snapshot retains the visible plan and available ledger metadata, including
priorities and dependencies. Displaying completion never grants approval,
changes scheduler bindings or starts a turn. The original task list stays
untouched. If the helper fails, the TUI uses the native plan. Reopen the
session to retry. Unset `CAT_PANEL_AUTO` to disable automatic journals.

Run [the isolated tests](../examples/goal-graph/test_auto.mjs) with
`"$CAT_NODE" examples/goal-graph/test_auto.mjs "$CAT_PANEL_RUNTIME"`.

## 32 Resume the lead after a worker report

[Patch 32](../patches/0032-agent-report-wake.patch) requires the automation
budget in patch 29. Enable `wake_on_agent_messages = true` under `[features]`
on the server running the conversation. Leave it off to keep manual pickup.

The lead can finish its turn and accept unrelated input while a worker runs.
A terminal result or an explicit worker report to the parent can wake the
idle lead once per live worker turn. A completion indicator alone has no
message to deliver. The native mailbox handles messages during active turns.

The server checks the parent, active goal, optional graph group and revision,
token budget and both usage windows. A pause, interruption, expired checkpoint
or unavailable quota prevents automatic sampling. Manual prompts remain
available. Wake permissions are process-local and bounded to 1,024 worker
bindings. A restart loses outstanding permissions. Inspect the worker history
before resuming manually after an ambiguous interruption. This patch does
not replay work or guarantee delivery across a crash.

## 33 Give workers a rolling budget and show refusals in Tasks

[Patch 33](../patches/0033-agent-usage-window.patch) changes how patches 29
and 32 handle workers. A lead can delegate without setting a native goal.
An existing goal must be active. Its explicit token limit still applies.
The lead's cumulative usage no longer consumes the worker pool. Ordinary
automatic goal turns keep the original goal checks.

The server holds one worker slot per profile. Before a worker turn it
reserves `agent_tokens` (30,000 by default) against a rolling 24-hour
pool of `goal_tokens` (200,000 by default). A normal final reply replaces
the reservation with the increase in uncached input plus output tokens.
Missing usage or an interrupted turn leaves the reservation in place.
A single response can exceed its reservation. The next request checks
the limit again. Both subscription windows still apply.

The local server stores timestamp and token pairs in `agent-usage-v1`
under `CODEX_HOME`. A restart keeps these charges. Each expires 24 hours
after its own timestamp. A damaged ledger blocks new workers.

Press Alt+T to read the last refusal below the Tasks header, even with
an empty plan. The line stays above the scrolling list. A successful worker
admission clears it. A known renewal time uses the local clock.
The server and TUI must share a local profile for this notice. Only the
originating thread reads its reason code. Label overrides use
`CODEX_TASK_PROGRESS_LABELS` like the other task details.
