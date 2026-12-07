# Schedule turns in existing Codex sessions

## Contents

- [How it works](#how-it-works)
- [Linux setup](#linux-setup)
- [Inspect and stop a job](#inspect-and-stop-a-job)
- [Porting to another OS](#porting-to-another-os)
- [Verification](#verification)

## How it works

A user-level timer starts a worker that sends a saved prompt to an existing Codex session UUID. The worker calls `codex queue --resume` through a local app server. The server that owns the session starts a regular model turn with that session's settings. Codex stores the answer in the same conversation, where it is visible in an open TUI or on reopening the session later.

The worker assigns a run UUID, records it before submission, and prefixes the prompt with a run marker. It records the queue receipt separately from actual execution. A successful CLI exit confirms queuing only. The worker searches the target session's history for the input with that marker, uses its turn ID, and marks the run `answered` only after that turn completes with a nonempty answer.

Jobs have independent prompts, calendars, time zones, targets, and expiration times. Admission is shared by jobs for the same session UUID. It allows one unresolved submission and at most one new admission per 120 seconds. Uncertain delivery blocks new submissions for that session until the existing run can be reconciled or withdrawn. The worker may request resume twice more on the same queued input. It never uses a fresh queue entry as a retry.

## Linux setup

The [implementation](../examples/scheduler/schedule.py) needs Python 3.11 or newer, an IANA time-zone database, a systemd user manager, [websocat](https://github.com/vi/websocat), and a compatible Codex binary. Check that `codex queue --help` lists `--resume` and `--remote`. The app server also needs `thread/read`, `thread/queue/list`, `thread/queue/delete`, and `thread/resume`. Queue receipts and history records are version-dependent. See [verification](#verification) when changing Codex versions.

From the repository root, copy the example to a private per-user file:

```bash
mkdir -p ~/.config/codex-schedule
cp -i examples/scheduler/jobs.example.toml ~/.config/codex-schedule/jobs.toml
chmod 600 ~/.config/codex-schedule/jobs.toml
```

Set `codex` and `websocat` to the actual executable paths and `codex_home` to the profile that owns the sessions. Replace the placeholder `thread` UUID with an existing test session in that profile. Set `enabled = true` for that job, review its prompt and time zone, then enable it:

```bash
python3 examples/scheduler/schedule.py enable example-two-minutes
systemctl --user list-timers codex-schedule-example-two-minutes.timer
```

The input calendar uses systemd's wall-clock syntax with seconds fixed at `00`. The minimum spacing is two minutes, including across the hour boundary. `timezone` is a separate IANA name. `duration_hours` accepts 1–48 hours. `enable` updates a timer within its current lease. `enable JOB --renew` explicitly starts a new lease. Disable a job before assigning it a different session UUID. [systemd timer reference](https://freedesktop.org/software/systemd/man/latest/systemd.timer.html)

The default worker starts a separate local app server on a private Unix socket, with remote control disabled. An optional `socket` selects an existing app server at an absolute Unix socket path. The endpoint must belong to the same user and use the same `CODEX_HOME`. To route to an embedded TUI without its own socket, the worker writes to the shared queue for that `CODEX_HOME`. If the embedded server already owns the session, the queue command can report a resume refusal while still successfully delivering the input to the queue. The owner picks up the input when it can process the next turn.

For a session owned by the default scheduling server, you can reopen it through that endpoint:

```bash
codex resume --remote "unix://${XDG_RUNTIME_DIR}/codex-schedule/app-server.sock" '<SESSION_UUID>'
```

If the scheduling server needs network settings normally supplied by your shell, set `environment_file` to a private file in systemd `EnvironmentFile` format. It is read when the worker's own app server starts. Keep live job definitions, model credentials, and network files outside the repository. The model provider may use the network even though control of the scheduler and the app server endpoint is local.

The generated timer has `Persistent=false`, so it skips ticks missed while the user manager was inactive. When the enabled timer starts again after login, the next service invocation checks the original expiration. The worker also rechecks expiration immediately before admitting a run. With a normal login-scoped user manager the schedule is inactive while logged out. An OS wake-up or delayed timer may still invoke the worker. The lease and per-session admission rules still apply.

## Inspect and stop a job

```bash
python3 examples/scheduler/schedule.py status example-two-minutes
journalctl --user -u codex-schedule-example-two-minutes.service
python3 examples/scheduler/schedule.py disable example-two-minutes
```

`status` reports the lease, the last run, and the job occupying the session if there is one. Use the run UUID to correlate diagnostics with the marker in the chat. The worker prints identifiers and state changes without echoing the submitted prompt or answer.

| No. | State                   | Evidence                                                                              |
| --- | ----------------------- | ------------------------------------------------------------------------------------- |
| 1   | `submitting`            | The run marker is durable and a queue submission may have started.                    |
| 2   | `queued`                | The queue receipt identifies the target session and accepted entry.                   |
| 3   | `queued_resume_refused` | The queue accepted the entry and the CLI reported a resume refusal.                   |
| 4   | `uncertain`             | No matching receipt was confirmed. Later checks can still find the entry or the turn. |
| 5   | `started`               | The target history contains the marked input and its turn ID.                         |
| 6   | `answered`              | The same turn completed with a nonempty answer.                                       |
| 7   | `ended_without_answer`  | The same turn ended without a nonempty answer.                                        |
| 8   | `withdrawn`             | The server confirmed deletion of the verified queue entry.                            |

`disable` revokes the lease and disables the timer. It attempts to remove only that job's verified queued entry. An already started turn continues. A service exit code of 2 can mean the observation window ended before an answer was verified. Check `status` again after the turn has had time to finish. If the history or server is inaccessible or proof remains ambiguous, inspect the target session and queue before re-enabling or changing saved state. Do not clear the state merely to force a retry. The reference observer expects a plain JSONL rollout under this profile's `sessions` directory. Archived or differently stored sessions are outside this implementation's supported path.

When no jobs or sessions need the dedicated scheduling server, you can stop it with `systemctl --user stop codex-schedule-server.service`.

## Porting to another OS

A port can use the native scheduler to start a short-lived worker. Keep the delivery and observation rules independent of the OS timer. The Linux code puts the timer adapter in `Scheduler.enable` and `Scheduler.stop`, the local RPC transport in `AppServer`, and answer correlation in `observe`.

| No. | Responsibility               | Linux reference                                                  | What a port must preserve                                                                                                                                                                                                                       |
| --- | ---------------------------- | ---------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Wake-up and lifecycle        | User service and systemd calendar timer                          | Carry a user identity, job ID, IANA time zone, and finite lease. Reject expired triggers and skip missed occurrences instead of replaying them as a batch.                                                                                      |
| 2   | Durable admission            | Per-session `flock`, atomic JSON replacement                     | Serialize across all jobs sharing a session UUID, persist the run ID before submission, and enforce the two-minute minimum using state that survives restart.                                                                                   |
| 3   | Owner resolution             | Same-user Unix socket, profile check during RPC initialization   | Use a Codex-supported local transport, verify peer ownership and profile, and validate the session UUID returned by the server before submitting. If another server owns the session, reconcile through the shared queue or its local endpoint. |
| 4   | Submission and recovery      | `codex queue --resume`, queue lookup, bounded `thread/resume`    | Record the receipt separately from a resume error. After an ambiguous result, look up the original run marker. Retry only resume of the verified entry, never submission of another prompt.                                                     |
| 5   | Turn and answer verification | Read the target rollout from the last known byte position        | Tie the marked input to a turn ID from the target session. Accept a nonempty completed answer only for that turn. A versioned API or event feed can replace JSONL when it provides the same evidence.                                           |
| 6   | Stop and diagnostics         | Disable the timer, then delete a matching queue entry if present | Report an unverified outcome as unresolved, revoke the lease, and restrict withdrawal to an entry that matches the run and receipt. Preserve already-running turns.                                                                             |

On macOS, a `launchd` LaunchAgent is a starting point for the wake-up adapter. Calendar events can behave differently during sleep, so keep lease and missed-run decisions in the worker. [Apple timed jobs guide](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/ScheduledJobs.html)

On Windows, Task Scheduler can launch the worker in the intended account. `IgnoreNew` prevents duplicate instances of the same scheduled task. It does not serialize different tasks for one session, so retain a separate per-session lock. Leave `StartWhenAvailable` disabled for the skip-missed-runs policy. Verify that the Codex version and local transport on that platform support the queue operations before accepting jobs. [Multiple instances](https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-multipleinstancespolicy-settingstype-element), [missed triggers](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-startwhenavailable)

## Verification

Run the Linux tests without starting a timer or sending a model request:

```bash
python3 -B -m unittest discover -s examples/scheduler
```

Before shipping a port or changing Codex versions, use disposable sessions to verify an open embedded TUI, a closed TUI with a local app server, a worker restart followed by a later tick, and a queue receipt accompanied by refusal to resume. Also verify the actual answer is visible in the original conversation, an unrelated turn cannot satisfy the run, and lost receipts, concurrent ticks, and explicit withdrawal do not create duplicate inputs.
