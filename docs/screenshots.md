# Screenshot gallery

The screenshots show the visible changes in the combined Codex build. The sessions, paths, plan data, and status-line values are synthetic. The spotlight keeps the relevant regions at their original brightness and dims the surrounding terminal. Each caption describes what to look for. The [patch guide](patches.md) gives the steps to verify each feature.

## Contents

1. [Wrapped local links](#01-wrapped-local-links)
2. [Line scrolling and reasoning shortcuts](#02-line-scrolling-and-reasoning-shortcuts)
3. [Session title search](#03-session-title-search)
4. [Goal shortcuts](#04-goal-shortcuts)
5. [Retry status](#05-retry-status)
6. [Notification session routing](#06-notification-session-routing)
7. [Persist the latest plan](#07-persist-the-latest-plan)
8. [Task progress metadata](#08-task-progress-metadata)
9. [Task counts in the MCP snapshot](#09-task-counts-in-the-mcp-snapshot)
10. [Multiline status line](#10-multiline-status-line)
11. [Ctrl+Click on status-line links](#11-ctrlclick-on-status-line-links)
12. [Task panel](#12-task-panel)
13. [Empty task feedback](#13-empty-task-feedback)
14. [Align task numbers](#14-align-task-numbers)
15. [Guide wrapped task details](#15-guide-wrapped-task-details)
16. [Highlight the task counter on hover](#16-highlight-the-task-counter-on-hover)
17. [Restore plans after compaction](#17-restore-plans-after-compaction)
18. [Compact and continue](#18-compact-and-continue)
19. [Refresh after a saved reset](#19-refresh-after-a-saved-reset)
20. [Recover the status line after a slow MCP read](#20-recover-the-status-line-after-a-slow-mcp-read)
21. [Show server overload in the status line](#21-show-server-overload-in-the-status-line)
22. [Open local Word documents](#22-open-local-word-documents)
23. [Select text in the task panel](#23-select-text-in-the-task-panel)
24. [Continue after a background command](#24-continue-after-a-background-command)
25. [Manage background commands](#25-manage-background-commands)
26. [Open the background command panel](#26-open-the-background-command-panel)
27. [External link handler](#27-external-link-handler)
- [30 Live CAT task panel](#30-live-cat-task-panel)
- [31 Resume an existing plan](#31-resume-an-existing-plan)
- [33 Why an agent cannot start](#33-why-an-agent-cannot-start)
- [Active Git project](#active-git-project)

## 01 Wrapped local links

In a narrow terminal, a local Markdown link can span several screen rows. Before the fix, Ctrl+Click on a continuation row did nothing. A local HTML link containing an anchor could also fail on a single row.

The screenshot shows one link across two rows. Ctrl+Click on either row opens the same HTML file at the `#details` section. The click test captures the full destination from both rows and separately checks that a source-file link opens the editor at its requested line and column.

![One local HTML link with a #details anchor spans two terminal rows](screenshots/01-wrapped-local-links.png)

## 02 Line scrolling and reasoning shortcuts

In the full-screen chat, Shift+Up and Shift+Down scroll the transcript by one visible row per press or repeat event. The input field stays in place. Page Up and Page Down keep their page scrolling.

![Before scrolling, check 46 is the first visible row and a draft is in the input field](screenshots/02-line-scroll-before.png)

![After one Shift+Up, check 45 enters at the top and the draft is still on the same row](screenshots/02-line-scroll-up.png)

Alt+Comma lowers reasoning effort and Alt+Period raises it. Both bindings appear in the keymap picker.

![The keymap picker lists Alt+Comma and Alt+Period for reasoning effort](screenshots/02-reasoning-keybindings.png)

## 03 Session title search

Several conversations can share a working directory, which makes directory matches too broad when you remember the session's title. Agents, Resume, and Fork match the search against session titles by default. Fuzzy matching accepts partial or noncontiguous text.

In Agents, search for `Q B Re` to find `Quasar Build Release` by the beginnings of its three words. The patch guide covers the same check in Resume and Fork.

![The Agents name search finds one of two sample sessions](screenshots/03-session-title-search.png)

## 04 Goal shortcuts

Type `/gr` to resume a paused goal and `/gc` to clear the goal in the current conversation. These are short forms of `/goal resume` and `/goal clear`. The first capture shows the goal active after resuming it.

![The goal is active again after entering /gr](screenshots/04-goal-shortcuts-resumed.png)

The second capture shows the confirmation after clearing the same goal.

![The TUI reports that the goal was cleared](screenshots/04-goal-shortcuts.png)

## 05 Retry status

A long wait after a failed request can look like ordinary work in the TUI. The retry header appears from the first scheduled attempt, including for a WebSocket request, and shows the attempt count, HTTP code when available, and delay. The screenshot shows attempt 1 of 3 after HTTP 429 with 399 seconds until the next request.

![A retry header shows attempt 1 of 3, HTTP 429, and a 399-second delay](screenshots/05-retry-status.png)

## 06 Notification session routing

A notification can ask you to review a reply in one session while you are working in another. Clicking it lets a desktop hook send the target session ID to the Codex TUI over a local socket. The TUI opens that session in the same window, with its conversation history ready to read.

Before the request, the window shows `Quasar Build Release`.

![Quasar Build Release is open before the notification request](screenshots/06-notification-session-routing-before.png)

The test sends the same local request that the notification hook would send after a click. The window switches to `Documentation Review` and shows the reply about the installation guide.

![The same window shows Documentation Review and its installation-guide reply](screenshots/06-notification-session-routing.png)

## 07 Persist the latest plan

The app server reads the last successful plan update from session history and returns it when the session is reopened or forked. The TUI can restore the plan before a new model turn. An explicitly empty plan clears an earlier plan.

The first capture shows the checklist immediately before the session closes.

![The session has one completed task and an active packaging step before closing](screenshots/07-persist-update-plan-before.png)

After reopening, the same checklist and task count return before any new model request.

![The reopened session shows the active packaging step and one of three tasks complete](screenshots/07-persist-update-plan.png)

## 08 Task progress metadata

A task can retain elapsed time across updates to its title when the agent keeps the same task ID. It can also carry a percentage, an estimated time remaining, and descriptions of the current work and remaining work. Those fields give the task panel enough detail to show what is happening during a turn.

In this capture the active step has moved from packaging to verifying the archive. The task panel shows the updated 82%, its elapsed time and ETA, and the next step. The task keeps its original start time through the update. ETA uses the local clock and includes the date when it falls on a later day.

![The task panel shows elapsed time, ETA, 82% progress, and what remains](screenshots/08-task-progress-metadata.png)

## 09 Task counts in the MCP snapshot

A custom status line needs the completed and total counts to render task progress. The Codex TUI adds both values to the snapshot before sending it to the configured MCP provider. The example provider exposes the received data as `MCP snapshot: Tasks 1/2` in the screenshot.

![A diagnostic status line renders one completed task out of two from the MCP snapshot](screenshots/09-statusline-task-counts.png)

## 10 Multiline status line

The personal status line includes the session, goal, context, quotas, Git information, tasks, model, and version. The field-by-field Spotlight uses fictional values, including an optional five-hour quota. The [status line guide](statusline.md) describes the setup and each field.

![Personal status line with Spotlight captions for each field](screenshots/10-personal-statusline-fields.png)

The TUI supplies the available width and goal to the local status-line provider. The example layout starts with the session title and goal. The bottom row groups context, quota, and Git on the left, and task count, model, and version on the right when space permits.

With a short goal, the footer uses two lines.

![Two status-line rows with a short sample goal](screenshots/10-multiline-statusline.png)

### Long goal

A longer goal fills the rest of the first row and one extra row. An ellipsis marks text beyond that limit, and the resource row stays at the bottom.

![A long goal uses one extra row above the resource row and ends in an ellipsis](screenshots/10-multiline-statusline-long-goal.png)

## 11 Ctrl+Click on status-line links

A status-line provider can attach a repository URL to the project name. Ctrl+Click on that name asks the TUI to open the URL in the browser. The screenshot shows the project label `sample-project` in the footer. The click test intercepts the browser launch and checks the emitted URL.

![The sample-project name appears as a repository link in the footer](screenshots/11-footer-ctrl-click-links.png)

## 12 Task panel

Press Alt+T, or click the task count in the footer, to open and close the current plan while a turn is running. The panel sits above the input field, scrolls when the list is long, and shows the configured key in its header.

The screenshot shows the panel expanded during a turn. The footer counter remains visible and the input field is available below the panel.

![The task panel is expanded above the input while Codex is working](screenshots/12-tasks-panel.png)

## 13 Empty task feedback

When a session has an empty plan, the footer shows `No tasks` in place of the counter. Alt+T gives the label a one-second highlight to acknowledge the keypress. The screenshot captures the label during that highlight. The timing check confirms that it returns to its regular appearance.

![The footer highlights No tasks after Alt+T](screenshots/13-empty-tasks-feedback.png)

## 14 Align task numbers

Top-level numbers share a right edge. Subtasks start two columns farther right per level. In this 52-column terminal, the long title for `7.20` wraps under its own text.

![Tasks panel showing aligned top-level numbers 7, 17, and 123, two levels of subtasks, and a wrapped subtask title](screenshots/14-task-number-alignment.png)

## 15 Guide wrapped task details

The guide runs through every detail row under the active task, including wrapped lines in a 52-column terminal. It stops before the next task title.

![The vertical guide connects wrapped progress details under the active task](screenshots/15-task-detail-guide-narrow.png)

## 16 Highlight the task counter on hover

The task counter uses the terminal's hover color when you point at it, and a click opens or closes the task panel. The label keeps the same width, including in the compact layout. With an empty list, `No tasks` keeps its ordinary appearance when pointed at.

![The task counter at rest in a sample Codex session](screenshots/16-task-counter-normal.png)

![The same task counter after moving the pointer over it](screenshots/16-task-counter-hover.png)

## 17 Restore plans after compaction

After reopening a compacted session through `/resume`, the counter shows `Tasks 1/3` before a new model turn. Open the panel with Alt+T to see the saved task and its progress.

![The reopened session shows its saved plan and active task progress](screenshots/17-restore-compacted-plan.png)

## 18 Compact and continue

Send `/cc` during an active turn. The main screen confirms the pause request
while Codex finishes the current safe step.

![The /cc confirmation is visible under Working while the sample release check is still running](screenshots/18-compact-and-continue-waiting.png)

At the next safe step, Codex prepares the handoff with the session's tools
and verifies the project notes. It then compacts the conversation and
continues in the same session.

The full transcript (`Ctrl+T`) shows the original response, the completed
compaction, and the first response after work resumes.

![The sample session shows the original response, completed compaction, and resumed response](screenshots/18-compact-and-continue.png)

## 19 Refresh after a saved reset

Both images show the same open TUI. A second CLI window redeems the saved
reset through `/usage`. This window refreshes its saved-reset count and
hides the spent allowance while keeping the weekly usage visible.

![The independent session shows the available saved reset](screenshots/19-reset-before.png)

![The same open session omits the saved reset after redemption in the other window](screenshots/19-reset-after.png)

## 20 Recover the status line after a slow MCP read

The same open TUI keeps the most recent footer while the synthetic MCP
provider responds late. The next read succeeds and the footer changes
without a manual restart.

![The prior footer remains visible during the delayed response](screenshots/20-statusline-waiting.png)

![The renewed footer appears after the automatic retry](screenshots/20-statusline-recovered.png)

## 21 Show server overload in the status line

The footer shows the first of five possible retries in red beside `No tasks`.
The label updates on each overload retry and disappears when the response
resumes. The capture comes from a running TUI connected to a local
Responses fixture that emits a server overload error.

![Codex shows Overloaded 1/5 in red before No tasks](screenshots/21-overload-footer.png)

## 22 Open local Word documents

Ctrl+Click either highlighted Word link to use the system's default
application. In the capture, the draft name contains a space and uses an
uppercase extension. The source link still opens at line 12, column 3.

![Word document links and a source link with line and column](screenshots/22-local-word-documents.png)

## 23 Select text in the task panel

Drag across the task panel to select text while Codex is working. The screenshot shows a selection that spans the current action and the next step. With Copy on select enabled, Codex copies both rows when you release the mouse button.

![The current action and next step are selected in the Tasks panel during an active turn](screenshots/23-task-panel-selection.png)


## 24 Continue after a background command

Codex starts a fresh turn in the same conversation when the sample
command exits. If the conversation is busy, the completion waits for
the active turn to finish. Requesting exit while the command is still
running opens a confirmation.

![The TUI shows the original background command and the automatic follow-up](screenshots/24-background-command-follow-up.png)

![The exit confirmation offers to keep the command running or stop it and quit](screenshots/24-background-command-exit.png)

## 25 Manage background commands

The user asks which checks are still running. Codex lists the commands
in the conversation and identifies the release check as the one that
will start a follow-up on exit.

![Codex lists two running checks and identifies which check will start a follow-up](screenshots/25-background-command-management.png)

## 26 Open the background command panel

The footer counter opens a panel with live commands and their elapsed
times. The archive verification runs without a follow-up. The release
check will start another turn when it exits.

![Open background panel showing two commands, elapsed time, and different follow-up settings](screenshots/26-background-commands-panel.png)

## 27 External link handler

The highlighted meeting link and custom URI both go to the configured opener on Ctrl-click. Clicking the highlighted `sample.rs:12:3` link opens the editor at line 12, column 3.

![Sample links in the fullscreen transcript, with application and editor destinations](screenshots/27-external-link-handler.png)

## 30 Live CAT task panel

The session stayed paused while two nested checks arrived from the journal. This terminal capture shows all four rows after reopening the session. Press Alt+T to inspect the plan. [Set up the journal reader](patches.md#30-live-cat-task-panel).

![A paused release plan with a package check, an archive check and a nested checksum check](screenshots/30-cat-task-panel.png)

## 31 Resume an existing plan

Open an older conversation with `/resume` and press Alt+T. The first visit imports the saved plan. Here the agent changed task 7.20 from reviewing packaging notes to publishing release notes. The second visit shows that change and the completed archive check exactly once. [Configure automatic journals](patches.md#31-automatic-cat-journals-for-new-and-existing-sessions).

![The reopened session shows one completed archive check and one active publishing step](screenshots/31-auto-cat-journal.png)

## 33 Why an agent cannot start

Press Alt+T to see why Codex declined a worker request. Here another agent holds the only slot. The reason stays above the list while you scroll. If the rolling budget is exhausted, the same line shows the next known renewal time in your local time zone. [How worker usage is counted](patches.md#33-give-workers-a-rolling-budget-and-show-refusals-in-tasks).

![The yellow refusal above the release checklist leaves the active packaging step visible](screenshots/33-agent-usage-window.png)

## Active Git project

The session started in a release workspace and checked two separate repositories. After the check in Beta, the project link, branch, and working-tree status all describe Beta. Work back in the release workspace returns the footer to that directory.

![The live Codex TUI highlights the completed Beta check and the project's matching footer fields](screenshots/active-git-project.png)
