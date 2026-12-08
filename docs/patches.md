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

The task panel right-aligns one-, two-, and three-digit task numbers, so the periods and the task titles line up. Task titles remain readable when they wrap in a narrow terminal.

**Acceptance check** — Open a plan with tasks numbered 8, 17, and 123 at 52 and 134 columns. Verify that the periods and title starts share their respective columns.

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

## Translating task progress labels

Codex 0.174.0 has no shared TUI translation catalog. The task panel uses English progress labels by default. To override them, copy
[the example JSON](../examples/task-progress-labels.json), translate its values, and
set `CODEX_TASK_PROGRESS_LABELS` to the file when launching Codex. The process
loads the file on first use. Restart Codex after editing the translations.
Keys you omit use their English values. An unreadable or invalid file uses
the English defaults.
