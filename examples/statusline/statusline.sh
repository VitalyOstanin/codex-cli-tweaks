#!/bin/sh
# Snapshot JSON arrives on stdin. Keep it open while loading this file's Python.
exec /usr/bin/python3 /dev/fd/3 3<<'PYTHON'
from datetime import datetime, timedelta, timezone
import json
import locale
import math
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
import unicodedata
from urllib.parse import unquote, urlsplit
from uuid import UUID


MOSCOW = timezone(timedelta(hours=3))
GIT_BUDGET = 0.45
GIT_CACHE_SECONDS = 10
PROJECT_HISTORY_BYTES = 2 * 1024 * 1024
DEFAULT_ITEMS = (
    "thread-name", "model-with-reasoning", "task-progress", "context-used", "weekly-limit",
    "five-hour-limit", "current-dir", "git-branch", "codex-version", "branch-changes",
)


def quota_windows(account):
    """Index the Codex account's current windows by duration."""
    for snapshot in account.get("rate_limits", []):
        if snapshot.get("limit_id") == "codex":
            return {
                window["window_minutes"]: window
                for window in (snapshot.get("primary_limit"), snapshot.get("secondary_limit"))
                if window is not None and isinstance(window.get("window_minutes"), int)
            }
    return {}


def numeric(value):
    return type(value) is int or (isinstance(value, float) and math.isfinite(value))


def quota_data(window, minutes, now):
    if window is None or not numeric(used := window.get("used_percent")):
        return None
    used = min(100, max(0, used))
    reset = window.get("resets_at")
    if type(reset) is not int or reset <= now:
        return used, None, None, None
    try:
        timestamp = datetime.fromtimestamp(reset, MOSCOW)
    except (ValueError, OverflowError, OSError):
        return used, None, None, None
    remaining = reset - now
    duration = minutes * 60
    elapsed = max(0, duration - remaining) / duration * 100
    return used, elapsed, remaining, timestamp


def repository_url(remote):
    if not remote:
        return None
    scp = re.fullmatch(r"(?:[\w.-]+@)?([\w.-]+):([^/].*)", remote)
    if scp:
        host, path = scp.groups()
        scheme, port = "https", None
    else:
        try:
            parts = urlsplit(remote)
            host, path = parts.hostname, parts.path.strip("/")
            has_web_scheme = parts.scheme in ("http", "https")
            port = parts.port if has_web_scheme else None
        except ValueError:
            return None
        if parts.scheme not in ("https", "http", "ssh", "git") or parts.query or parts.fragment:
            return None
        scheme = parts.scheme if has_web_scheme else "https"
    if not host or not re.fullmatch(r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*", host):
        return None
    path = path.removesuffix(".git")
    segments = path.split("/")
    host = host.lower()
    # Match the forge independently of the transport used by Git.
    has_web_ui = (host == "github.com" or bool({"gitlab", "gitea"}.intersection(host.split(".")))
                  or "gitea" in segments[:-2])
    if not has_web_ui:
        return None
    if len(segments) < 2 or any(
        name in (".", "..") or not re.fullmatch(r"[\w.~-]+", name) for name in segments
    ):
        return None
    return f"{scheme}://{host}{f':{port}' if port else ''}/{path}"


def git_fields(cwd, clock=time.monotonic):
    if not cwd:
        return None, None, None
    start = clock()

    def git(*arguments):
        budget = GIT_BUDGET - (clock() - start)
        if budget <= 0:
            return None
        try:
            result = subprocess.run(
                ("git", "--no-optional-locks", "-C", cwd, *arguments),
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                errors="replace", timeout=budget, check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        return result.stdout.strip() if result.returncode == 0 else None

    status = git("status", "--porcelain=v2", "--branch", "--untracked-files=normal")
    if status is None:
        return None, None, None
    remotes = sorted((git("remote") or "").splitlines(), key=lambda name: (name != "origin", name))
    url = next((url for name in remotes if (url := repository_url(git("remote", "get-url", name)))), None)
    branch = None
    tracking = False
    divergence = None
    dirty = False
    for line in status.splitlines():
        if line.startswith("# branch.head "):
            branch = line.removeprefix("# branch.head ")
            if branch == "(detached)":
                branch = "HEAD"
        elif line.startswith("# branch.upstream "):
            tracking = True
        elif match := re.fullmatch(r"# branch\.ab \+(\d+) -(\d+)", line):
            divergence = [int(value) for value in match.groups()]
        elif not line.startswith("# "):
            dirty = True
    return branch, {"tracking": tracking, "divergence": divergence, "dirty": dirty}, url


def cached_git_fields(cwd):
    cache_name = os.environ.get("CODEX_STATUSLINE_GIT_CACHE")
    if not cache_name or not cwd:
        return git_fields(cwd)
    cache = Path(cache_name).with_suffix(".tracking.json")
    now = time.monotonic()
    try:
        cached_at, cached_cwd, fields = json.loads(cache.read_text())
        if cached_cwd == cwd and 0 <= now - cached_at < GIT_CACHE_SECONDS:
            return fields
    except (OSError, TypeError, ValueError):
        pass
    fields = git_fields(cwd)
    try:
        cache.write_text(json.dumps((now, cwd, fields)))
    except OSError:
        pass
    return fields


def project_event_paths(record, session_cwd):
    payload = record.get("payload", {})
    if record.get("type") != "event_msg" or payload.get("type") != "item_completed":
        return []
    item = payload.get("item", {})
    if item.get("status") != "completed":
        return []
    if item.get("type") == "FileChange":
        changes = item.get("changes", {})
        return [(change.get("move_path") or path, session_cwd) for path, change in changes.items()]
    if item.get("type") != "CommandExecution" or item.get("exit_code") != 0:
        return []
    cwd = local_project_path(item.get("cwd"), session_cwd)
    if cwd is None:
        return []
    actions = item.get("parsed_cmd", [])
    for action in reversed(actions):
        if action.get("type") != "unknown":
            continue
        try:
            words = shlex.split(action.get("cmd", ""))
        except ValueError:
            continue
        if len(words) >= 3 and words[0] in {"git", "make"} and words[1] == "-C":
            return [(words[2], str(cwd))]
        if len(words) >= 4 and words[0] == "cd" and words[2] == "&&":
            return [(words[1], str(cwd))]
    if not actions or any(action.get("type") == "unknown" for action in actions):
        return [(str(cwd), session_cwd)]
    return [
        (action.get("path") or str(cwd), str(cwd))
        for action in actions
        if action.get("type") in {"read", "search", "list_files"}
    ]


def local_project_path(value, base):
    if not isinstance(value, str) or not value or "\x00" in value:
        return None
    if value.startswith("file:"):
        uri = urlsplit(value)
        if uri.netloc not in ("", "localhost") or uri.query or uri.fragment:
            return None
        value = unquote(uri.path)
    path = Path(value)
    if not path.is_absolute():
        if not base:
            return None
        path = Path(base) / path
    return path


def project_git_root(path, deadline):
    if path.name in {"AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md"}:
        return None
    if ".claude" in path.parts or ".codex" in path.parts:
        return None
    settings = os.environ.get("CODEX_STATUSLINE_PROJECT_EXCLUDES", "")
    if any(path == excluded or excluded in path.parents
           for entry in settings.split(os.pathsep) if entry
           for excluded in [Path(entry).expanduser()]):
        return None
    directory = path if path.is_dir() else path.parent
    if not directory.is_dir():
        return None
    budget = deadline - time.monotonic()
    if budget <= 0:
        return None
    try:
        result = subprocess.run(
            ("git", "--no-optional-locks", "-C", str(directory), "rev-parse", "--show-toplevel"),
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=budget, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def active_project_directory(thread, cwd):
    thread_id = thread.get("id")
    cache_name = os.environ.get("CODEX_STATUSLINE_GIT_CACHE")
    if not thread_id or not cache_name or os.environ.get("CODEX_STATUSLINE_ACTIVE_PROJECT") == "0":
        return cwd
    try:
        thread_uuid = UUID(thread_id)
        cache = Path(cache_name).with_suffix(".project.json")
        try:
            cached = json.loads(cache.read_text())
        except (OSError, ValueError):
            cached = {}
        if cached.get("thread") != thread_id:
            cached = {}
        history = cached.get("history")
        if not history or not Path(history).is_file():
            home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
            sessions = home / "sessions"
            pattern = f"rollout-*-{thread_uuid}.jsonl"
            match = None
            if thread_uuid.version == 7:
                timestamp = datetime.fromtimestamp((thread_uuid.int >> 80) / 1000, timezone.utc)
                for days in (0, -1, 1):
                    day = timestamp + timedelta(days=days)
                    match = next((sessions / day.strftime("%Y/%m/%d")).glob(pattern), None)
                    if match is not None:
                        break
            if match is None:
                match = next(sessions.glob(f"*/*/*/{pattern}"), None)
            if match is None:
                return cwd
            history = str(match)
            cached = {}
        root = cached.get("project")
        with Path(history).open("rb") as stream:
            info = os.fstat(stream.fileno())
            version = [info.st_ino, info.st_size, info.st_mtime_ns]
            if cached.get("version") == version:
                return root if root and (Path(root) / ".git").exists() else cwd
            previous = cached.get("version", [None, 0, None])
            if previous[0] == info.st_ino and previous[1] < info.st_size:
                complete_offset = cached.get("offset", 0)
            else:
                complete_offset = 0
                root = None
            start = max(complete_offset, info.st_size - PROJECT_HISTORY_BYTES)
            stream.seek(start)
            contents = stream.read(PROJECT_HISTORY_BYTES)
        lines = contents.split(b"\n")
        deadline = time.monotonic() + 0.10
        seen = set()
        for line in reversed(lines[int(start > complete_offset):-1]):
            if time.monotonic() >= deadline:
                break
            try:
                paths = project_event_paths(json.loads(line), cwd)
            except (ValueError, AttributeError, TypeError):
                continue
            for value, base in reversed(paths):
                path = local_project_path(value, base)
                if path is None or path in seen:
                    continue
                seen.add(path)
                if candidate := project_git_root(path, deadline):
                    root = candidate
                    break
            else:
                continue
            break
        cache.write_text(json.dumps({
            "thread": thread_id, "history": history, "version": version, "project": root,
            "offset": start + len(contents) - len(lines[-1]) if len(lines) > 1 else complete_offset,
        }))
        return root if root and (Path(root) / ".git").exists() else cwd
    except (OSError, ValueError, OverflowError, TypeError, subprocess.TimeoutExpired):
        return cwd


def text(value, color):
    return {"type": "text", "props": {"color": color}, "children": [value]} if value else None


def directory_part(label, url):
    node = text(label, "status-path")
    if node and url:
        return {"type": "link", "props": {"href": url}, "children": [node]}
    return node


def bold(value):
    return {"type": "bold", "children": [value]}


def row(items, *, wrap=False):
    return {"type": "row", "props": {"gap": 1, "wrap": "wrap" if wrap else "nowrap"}, "children": items}


def model_part(model, *, compact=False):
    name = model.get("display_name") or model.get("id") or "Codex"
    model_id = (model.get("id") or name).casefold()
    is_astra = "astra" in model_id.split("-")
    tier = (model.get("service_tier_display_name") or "").lower()
    reasoning = model.get("reasoning_level")
    if compact:
        name = name.removeprefix("GPT-").replace("-", "")
        reasoning = {"minimal": "Mi", "low": "L", "medium": "M", "high": "H",
                     "xhigh": "X", "max": "Ma", "ultra": "U"}.get(reasoning, reasoning)
    label = " ".join(part for part in (name, reasoning, tier) if part)
    color = "status-model"
    if is_astra:
        color = "red"
    elif model_id == "gpt-6.2-sol":
        color = "green"
    return text(label, color)


def tasks_part(progress):
    completed, total = progress.get("completed"), progress.get("total")
    if type(completed) is int and type(total) is int and 0 <= completed <= total and total > 0:
        return text(f"Tasks {completed}/{total}", "status-progress")
    return None


def overload_part(retry):
    if not isinstance(retry, dict):
        return None
    attempt = retry.get("attempt")
    if type(attempt) is not int or attempt < 1:
        return None
    maximum = retry.get("max_attempts")
    count = f"{attempt}/{maximum}" if type(maximum) is int and maximum >= attempt else str(attempt)
    return bold(text(f"Overloaded {count}", "red"))


def reset_weekday(timestamp):
    languages = os.environ.get("LANGUAGE", "").split(":")
    candidates = [os.environ.get("LC_ALL"), os.environ.get("LC_TIME"),
                  *languages, os.environ.get("LC_MESSAGES"), os.environ.get("LANG")]
    for candidate in candidates:
        if not candidate or candidate.split(".", 1)[0].upper() in ("C", "POSIX"):
            continue
        try:
            locale.setlocale(locale.LC_TIME, locale.normalize(candidate))
        except locale.Error:
            continue
        return timestamp.strftime("%A").lower()
    return ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")[timestamp.weekday()]


def limit_part(window, minutes, now, *, compact=None, show_reset=True):
    limit = quota_data(window, minutes, now)
    if limit is None:
        return None
    used, elapsed, remaining, timestamp = limit
    weekly = minutes == 10080
    color = "status-limit"
    if weekly:
        color = "green"
        if used > 80:
            color = "red"
        elif elapsed is not None and used > elapsed:
            color = "yellow"
    used_text = f"{int(used)}%"
    timing = ""
    time_parts = None
    if timestamp is not None:
        hours, mins = divmod(remaining // 60, 60)
        days, rest_hours = divmod(hours, 24)
        remaining_text = f"{days}d {rest_hours}h" if weekly else f"{hours}h {mins}m"
        reset_label = timestamp.strftime("%H:%M")
        if weekly and show_reset:
            reset_label = f"{reset_weekday(timestamp)} {timestamp:%d.%m} {reset_label}"
        timing = f"{int(elapsed)}% {remaining_text} {reset_label}"
        time_parts = (f"{int(elapsed):>2}%", remaining_text, reset_label)
    if weekly:
        if compact is not None:
            prefix = "7d" if compact else "7d: "
            used_label = text(f"{used_text:>3}".replace(" ", "\u00a0"), color)
            children = [prefix, bold(used_label)]
            if time_parts:
                passed, remaining_label, reset_label = time_parts
                if compact:
                    remaining_label = remaining_label.replace(" ", "")
                children.extend((
                    "[" if compact else " [",
                    bold(text(passed.replace(" ", "\u00a0"), "#e1e8f4")),
                    " ", text(remaining_label, "#82d6dd"),
                ))
                if show_reset:
                    children.extend((" ", text(reset_label, "#b5b7e9")))
                children.append("]")
            return {"type": "text", "props": {"color": "status-metadata"}, "children": children}
        children = ["7d: ", text(used_text, color)]
        if timing:
            children.append(f" [{timing}]")
        return {"type": "text", "props": {"color": "status-metadata"}, "children": children}
    label = f"5h{used_text}" if compact else f"5h: {used_text}"
    if timing and not compact:
        label += f" ({timing})"
    return text(label, color)


def short_directory(cwd):
    if not cwd:
        return None
    directory = Path(cwd)
    if directory.is_relative_to(Path.home()):
        return str(Path("~") / directory.relative_to(Path.home()))
    return cwd


def node_text(node):
    return node if isinstance(node, str) else "".join(map(node_text, node["children"]))


def cell_width(value):
    return sum(
        0 if unicodedata.category(char) in ("Mn", "Me", "Cf")
        else 2 if unicodedata.east_asian_width(char) in ("W", "F")
        else 1
        for char in value
    )


def prefix_length(value, width):
    for index, char in enumerate(value):
        width -= cell_width(char)
        if width < 0:
            return index
    return len(value)


def fit_text(value, width):
    if width < 1:
        return ""
    if cell_width(value) <= width:
        return value
    return value[:prefix_length(value, width - 1)].rstrip() + "…"


def joined_line(segments, width, *, separator=" · ", first_gap=None):
    if width <= 0:
        return []
    line = []
    for node in segments:
        if not node:
            continue
        gap = ""
        if line:
            gap = first_gap if first_gap is not None and len(line) == 2 else separator
        length = cell_width(node_text(node))
        if length + len(gap) > width:
            if not line:
                line.append({**node, "children": [fit_text(node_text(node), width)]})
                break
            continue
        line.extend((gap, node))
        width -= length + len(gap)
    return line


def goal_part(thread, compact):
    goal = thread.get("goal") or {}
    objective = " ".join(goal.get("objective", "").split())
    status = {"usageLimited": "usage limited", "budgetLimited": "budget limited"}.get(
        goal.get("status"), goal.get("status")
    )
    if not status or not objective:
        return None
    if compact:
        status = {"active": "A", "paused": "P", "complete": "C", "blocked": "B",
                  "usage limited": "U", "budget limited": "L"}.get(status, status)
    else:
        status = f"Goal {status}"
    return f"{status}: ", objective


def goal_spans(value, label_length):
    return [
        node for node in (
            text(value[:label_length], "status-metadata"),
            text(value[label_length:], "status-thread"),
        ) if node
    ]


def work_lines(fields, width, goal):
    title = fields.get("thread-name")
    first = joined_line([title], width)
    if not goal:
        return [first]

    label, objective = goal
    value = label + objective
    available = max(0, width - line_width(first) - bool(first))
    split = prefix_length(value, available)
    if 0 < split < len(value) and value[split] != " ":
        # Wrap on a word boundary unless that would introduce avoidable truncation.
        boundary = value.rfind(" ", 0, split)
        if boundary > 0:
            tail = value[boundary + 1:]
            word = tail.partition(" ")[0]
            if cell_width(word) <= width and (
                cell_width(tail) <= width or cell_width(value[split:]) > width
            ):
                split = boundary

    if prefix := value[:split].rstrip():
        if first:
            first.append(" ")
        first.extend(goal_spans(prefix, len(label)))
    remainder = value[split:].lstrip()
    if not remainder:
        return [first]
    continuation_label_length = max(0, len(label) - (len(value) - len(remainder)))
    return [first, goal_spans(fit_text(remainder, width), continuation_label_length)]


def line_width(nodes):
    return sum(cell_width(node_text(node)) for node in nodes)


def git_line(fields, width):
    directory = fields.get("current-dir")
    branch = fields.get("git-branch")
    changes = fields.get("branch-changes")
    parts = [node for node in (directory, branch, changes) if node]
    if line_width(parts) + max(0, len(parts) - 1) <= width:
        return joined_line(parts, width, separator=" ")
    parts = []
    if directory:
        label = fit_text(node_text(directory), 2 if width < 8 else 3)
        parts.append(directory_part(label, directory["props"].get("href")))
    if branch:
        parts.append({**branch, "children": [fit_text(node_text(branch), 2)]})
    if changes:
        parts.append(changes)
    return joined_line(parts, width, separator=" ")


def add_saved_reset(weekly, reset_credit):
    if not weekly or not node_text(weekly).endswith("]"):
        return None
    children = weekly["children"]
    return {**weekly, "children": [*children[:-1], " ", reset_credit, "]"]}


def resources_lines(fields, width, compact, short_weekly, *, allow_extra_row):
    context = fields.get("context-used")
    weekly = fields.get("weekly-limit")
    five = fields.get("five-hour-limit")
    separator = " " if compact else " · "
    tasks = fields.get("task-progress")
    model = fields.get("model-with-reasoning")
    version = fields.get("codex-version") if not compact else None
    last_cell = width - 1
    overload = fields.get("overload")
    right = joined_line([overload, tasks, model, version], last_cell, separator=" ")
    left_width = last_cell - line_width(right) - 1 if right else width

    def usage_with(quota):
        return [node for node in (context, quota, five) if node]

    def usage_width(usage):
        gaps = [separator] * max(0, len(usage) - 1)
        if gaps and context:
            gaps[0] = " "
        return line_width(usage) + sum(map(len, gaps))

    usage = usage_with(weekly)
    reset_credit = fields.get("reset-credit")
    extra = None
    git_width = line_width(git_line(fields, width))
    if reset_credit:
        expanded = add_saved_reset(weekly, reset_credit)
        short_expanded = add_saved_reset(short_weekly, reset_credit)
        if expanded and usage_width(usage_with(expanded)) + git_width + bool(git_width) <= left_width:
            usage = usage_with(expanded)
        elif allow_extra_row:
            for candidate in (expanded, short_expanded, reset_credit if not weekly else None):
                if candidate and line_width([candidate]) <= width:
                    extra = [candidate]
                    if weekly:
                        usage = usage_with(None)
                    break

    if version and usage_width(usage) > left_width:
        right = joined_line([overload, tasks, model], last_cell, separator=" ")
        left_width = last_cell - line_width(right) - 1 if right else width
    if not extra and short_weekly and weekly:
        short_usage = usage_with(short_weekly)
        repository_space = git_width + bool(git_width)
        if usage_width(usage) > left_width or (
            usage_width(short_usage) + repository_space <= left_width
            < usage_width(usage) + repository_space
        ):
            usage = short_usage
    line = joined_line(usage, max(0, left_width), separator=separator, first_gap=" " if context else None)
    repo_width = left_width - line_width(line) - bool(line)
    if repo_width > 0 and (repo := git_line(fields, repo_width)):
        line.extend((" " if line else "", *repo))
    if right:
        line.extend(("\u00a0" * (last_cell - line_width(line) - line_width(right)), *right, "\u00a0"))
    return [extra, line]


def multiline(fields, width, thread, compact, short_weekly):
    work = work_lines(fields, width, goal_part(thread, compact))
    resources = resources_lines(fields, width, compact, short_weekly, allow_extra_row=len(work) < 2)
    children = []
    for line in (*work, *resources):
        if line:
            if children:
                children.append("\n")
            children.extend(line)
    return {"type": "text", "children": children} if children else None


def git_status_part(changes):
    if changes is None:
        return None
    if changes["divergence"] is not None:
        ahead, behind = changes["divergence"]
        tracking = [text(f"↑{ahead}", "#82d6dd"), " ", text(f"↓{behind}", "#c6a9ec"), " "]
    else:
        tracking = ["upstream ?" if changes["tracking"] else "no upstream", " "]
    cleanliness = text("dirty" if changes["dirty"] else "clean", "yellow" if changes["dirty"] else "green")
    return {"type": "text", "props": {"color": "status-metadata"}, "children": [*tracking, cleanliness]}


def reset_credit_part(summary, now):
    if not isinstance(summary, dict) or type(count := summary.get("availableCount")) is not int or count <= 0:
        return None
    credits = summary.get("credits") or []
    dates = [credit["expiresAt"] for credit in credits
             if type(credit.get("expiresAt")) is int and credit["expiresAt"] > now]
    if len(credits) == count and credits and all(credit.get("expiresAt") is None for credit in credits):
        expiry = "no expiration"
    elif not dates or len(credits) != count:
        expiry = "expires ?"
    else:
        expiry = f"expires {datetime.fromtimestamp(min(dates), MOSCOW):%d.%m %H:%M}"
    label = f"Limit reset {expiry}" if count == 1 else f"Limit resets {count} next {expiry}"
    return text(label, "#a6da95")


def render(state, *, now=None):
    now = int(time.time()) if now is None else now
    thread = state.get("thread", {})
    items = state.get("config", {}).get("statusline_items", DEFAULT_ITEMS)
    cwd = thread.get("workspace", {}).get("cwd")
    width = state.get("app", {}).get("width")
    has_width = type(width) is int and width > 0
    compact = has_width and width < 80
    windows = quota_windows(state.get("account", {}))
    percent = thread.get("usage", {}).get("context", {}).get("used_percentage")
    context = None
    if numeric(percent):
        color = "red" if percent > 60 else "yellow" if percent > 40 else "green"
        context_value = f"{int(percent)}%"
        if has_width:
            context = text("c" if compact else "ctx: ", "status-metadata")
            context["children"].append(bold(text(context_value, color)))
        else:
            context = text(f"Ctx {context_value}", color)
    show_git = {"current-dir", "git-branch", "branch-changes"}.intersection(items)
    if show_git:
        cwd = active_project_directory(thread, cwd)
    branch, changes, url = cached_git_fields(cwd) if show_git else (None, None, None)
    tasks = tasks_part(thread.get("task_progress", {}))
    if compact and tasks:
        tasks = {**tasks, "children": [node_text(tasks).removeprefix("Tasks ")]}
    if not tasks:
        tasks = text("No tasks", "status-metadata")
    if "toggle_tasks" in state.get("app", {}).get("statusline_actions", []):
        tasks = {"type": "action", "props": {"action": "toggle_tasks"}, "children": [tasks]}
    fields = {
        "thread-name": text(thread.get("name"), "status-thread"),
        "model-with-reasoning": model_part(thread.get("model", {}), compact=compact),
        "task-progress": tasks,
        "context-used": context,
        "weekly-limit": limit_part(windows.get(10080), 10080, now, compact=compact if has_width else None),
        "five-hour-limit": limit_part(windows.get(300), 300, now, compact=compact if has_width else None),
        "current-dir": directory_part((Path(cwd).name or cwd) if has_width and cwd else short_directory(cwd), url),
        "git-branch": text(branch, "status-branch"),
        "codex-version": text(state.get("app", {}).get("cli_version"), "status-metadata"),
        "branch-changes": git_status_part(changes),
    }
    if has_width:
        short_weekly = None
        if "weekly-limit" in items:
            short_weekly = limit_part(windows.get(10080), 10080, now, compact=compact, show_reset=False)
        selected = {item: fields.get(item) for item in items}
        selected["overload"] = overload_part(thread.get("overload_retry"))
        if "weekly-limit" in items and "reset_credit_summary" in state.get("account", {}):
            selected["reset-credit"] = reset_credit_part(state["account"]["reset_credit_summary"], now)
        return multiline(selected, width, thread, compact, short_weekly)
    segments = [fields[item] for item in items if fields.get(item)]
    if not segments:
        return None
    return row([segments[0], *(row(["·", segment]) for segment in segments[1:])], wrap=True)


if __name__ == "__main__":
    json.dump(render(json.load(sys.stdin)), sys.stdout, ensure_ascii=False)
PYTHON
