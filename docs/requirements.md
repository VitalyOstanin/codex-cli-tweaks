# AI agent requirements

## Contents

- [How to read this catalog](#how-to-read-this-catalog)
- [Interaction requirements](#interaction-requirements)
- [Session and agent management](#session-and-agent-management)
- [Status and task visibility](#status-and-task-visibility)

## How to read this catalog

Use these checks when comparing clients or upgrading the patch series. A requirement can be covered by the upstream client, a patch, or an example configuration. The notes describe evidence for Codex 0.174.0. Where a workflow is only partly covered or still needs verification, record that before treating it as supported.

## Interaction requirements

| No. | ID    | Expected behavior                                                                                                                                                                                                 | Acceptance check                                                                                                                                                                                     |
| --- | ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | UI-01 | Scroll the chat by one visual row per Shift+Up or Shift+Down event, including key repeats. Keep the composer fixed. Page Up and Page Down scroll by a page.                                                       | Hold each shortcut in a long chat. Check both directions and the composer position.                                                                                                                  |
| 2   | UI-02 | Open web links, images, and local paths with Ctrl+Click. Every visible part of a wrapped link opens the same full destination, including query parameters, HTML anchors, and editor line and column when present. | Open plain and anchored HTML links and a path with line and column in wide and narrow terminals. Click both parts of each wrapped link and confirm that a plain click leaves the destination closed. |
| 3   | UI-03 | Undo the latest composer edit with Ctrl+Z or a configurable binding.                                                                                                                                              | Insert text, delete text, and undo each operation.                                                                                                                                                   |
| 4   | UI-04 | Show, remap, and disable shortcuts. Identify the commands involved in a binding conflict.                                                                                                                         | Remap and clear a binding, then assign two commands to the same key and inspect the conflict.                                                                                                        |
| 5   | UI-05 | Search the chat history and return to the composer with the draft intact.                                                                                                                                         | Create a draft, navigate among search matches, then return to the draft.                                                                                                                             |
| 6   | UI-06 | In the Codex TUI, increase and decrease reasoning effort with Alt+Period and Alt+Comma.                                                                                                                           | Check both effort bindings, then verify that Shift+Up and Shift+Down still scroll.                                                                                                                   |

The patch series carries fixes for wrapped local links. Use the other interaction checks when qualifying a build and its terminal configuration.

## Session and agent management

| No. | ID         | Expected behavior                                                                                                                                                                                                                                     | Acceptance check                                                                                                                           |
| --- | ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| 1   | SESSION-01 | Deliver a message to another session, including a busy or closed session, with distinct queued and delivered states.                                                                                                                                  | Target a busy and a closed session and check the queue and the target transcript.                                                          |
| 2   | SESSION-02 | Preserve drafts and pending messages when a session resumes.                                                                                                                                                                                          | Leave a draft and queued message, reopen the session, and check both.                                                                      |
| 3   | SESSION-03 | Find sessions by title when switching, resuming, or forking.                                                                                                                                                                                          | Search for a partial title while another session matches only by working directory. Check each entry point.                                |
| 4   | SESSION-04 | Manage agents, subagents, and sessions from one center. Show status and parent-child relationships. Open or switch to active conversations and resume saved sessions. Offer lifecycle actions supported by the selected object and its current state. | Open the center with an active session, a subagent, and a saved session. Check navigation and record which actions are available for each. |

The patch series extends title search in Agents, Resume, and Fork. The upstream [Agent Center](https://github.com/openai/codex/tree/rust-v0.174.0/codex-rs/tui/src/app/agent_center) provides a built-in starting point for SESSION-04. Verify action coverage by object type.

## Status and task visibility

| No. | ID        | Expected behavior                                                                                                                                                                  | Acceptance check                                                                                                        |
| --- | --------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| 1   | STATUS-01 | Support a configurable multiline status line with fields for session, goal, tasks, model, context, quotas, and project. Apply formatting changes on refresh.                       | Change a field or its formatting with the TUI open, then inspect the next refresh at wide and narrow widths.            |
| 2   | STATUS-02 | Show current and historical quota windows with start, reset, and actual usage when available. Show the next reset in local time with its time zone and distinguish window lengths. | Provide fixtures for separate quota windows and compare their timestamps and usage with the rendered values.            |
| 3   | STATUS-03 | Open the active plan and see each task's state and available progress details.                                                                                                     | Toggle the panel with empty, active, and cleared plans. Verify timing and progress when the fixture provides estimates. |

The patched TUI and [status-line example](../examples/statusline/) cover multiline rendering. The example shows current quota windows. Historical quota coverage remains to be verified. The patched task panel passed the empty, populated, and cleared plan checks.
