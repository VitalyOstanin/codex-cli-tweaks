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
import subprocess
import sys
import time
import unicodedata
from urllib.parse import urlsplit


MOSCOW = timezone(timedelta(hours=3))
GIT_BUDGET = 0.45
GIT_CACHE_SECONDS = 10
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

    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if branch is None:
        return None, None, None
    remotes = sorted((git("remote") or "").splitlines(), key=lambda name: (name != "origin", name))
    url = next((url for name in remotes if (url := repository_url(git("remote", "get-url", name)))), None)
    for remote in remotes:
        ref = git("symbolic-ref", "--quiet", f"refs/remotes/{remote}/HEAD")
        if ref and git("rev-parse", "--verify", "--quiet", ref):
            break
    else:
        ref = next((f"refs/heads/{name}" for name in ("main", "master")
                    if git("rev-parse", "--verify", "--quiet", f"refs/heads/{name}")), None)
    base = git("merge-base", "HEAD", ref) if ref else None
    diff = git("diff", "--no-ext-diff", "--numstat", f"{base}..HEAD") if base else None
    if diff is None:
        return branch, None, url
    plus = minus = 0
    for line in diff.split("\n") if diff else ():
        added, removed, *_ = line.split("\t")
        plus += int(added) if added.isdecimal() else 0
        minus += int(removed) if removed.isdecimal() else 0
    return branch, (plus, minus), url


def cached_git_fields(cwd):
    cache_name = os.environ.get("CODEX_STATUSLINE_GIT_CACHE")
    if not cache_name or not cwd:
        return git_fields(cwd)
    cache = Path(cache_name).with_suffix(".web.json")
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
        diff = node_text(changes)
        symbol = "=" if diff in ("No changes", "+0−0") else "±"
        remaining = width - line_width(parts) - len(parts)
        parts.append(changes if cell_width(diff) <= remaining else {**changes, "children": [symbol]})
    return joined_line(parts, width, separator=" ")


def resources_line(fields, width, compact, short_weekly):
    context = fields.get("context-used")
    weekly = fields.get("weekly-limit")
    five = fields.get("five-hour-limit")
    usage = [node for node in (context, weekly, five) if node]
    separator = " " if compact else " · "
    tasks = fields.get("task-progress")
    model = fields.get("model-with-reasoning")
    version = fields.get("codex-version")
    last_cell = width - 1
    right = joined_line([tasks, model, version], last_cell, separator=" ")
    left_width = last_cell - line_width(right) - 1 if right else width
    usage_width = line_width(usage) + max(0, len(usage) - 1) * len(separator)
    if context and len(usage) > 1:
        usage_width -= len(separator) - 1
    if version and (compact or usage_width > left_width):
        right = joined_line([tasks, model], last_cell, separator=" ")
        left_width = last_cell - line_width(right) - 1 if right else width
    if short_weekly and weekly and usage_width > left_width:
        usage = [node for node in (context, short_weekly, five) if node]
    line = joined_line(usage, max(0, left_width), separator=separator, first_gap=" " if context else None)
    repo_width = left_width - line_width(line) - bool(line)
    if repo_width > 0 and (repo := git_line(fields, repo_width)):
        line.extend((" " if line else "", *repo))
    if right:
        line.extend(("\u00a0" * (last_cell - line_width(line) - line_width(right)), *right, "\u00a0"))
    return line


def multiline(fields, width, thread, compact, short_weekly):
    children = []
    for line in (*work_lines(fields, width, goal_part(thread, compact)),
                 resources_line(fields, width, compact, short_weekly)):
        if line:
            if children:
                children.append("\n")
            children.extend(line)
    return {"type": "text", "children": children} if children else None


def compact_git_changes(plus, minus):
    def number(amount):
        for unit in ("", "k", "m", "g"):
            if amount <= 999 or unit == "g":
                return f"{amount}{unit}"
            amount = (amount + 500) // 1000
    return f"+{number(plus)}−{number(minus)}"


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
    branch, changes, url = cached_git_fields(cwd) if show_git else (None, None, None)
    branch_summary = None
    if changes is not None:
        added, removed = changes
        branch_summary = compact_git_changes(added, removed) if compact else (
            f"+{added} -{removed}" if added or removed else "No changes"
        )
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
        "branch-changes": text(branch_summary, "status-metadata"),
    }
    if has_width:
        short_weekly = None
        if "weekly-limit" in items:
            short_weekly = limit_part(windows.get(10080), 10080, now, compact=compact, show_reset=False)
        return multiline({item: fields.get(item) for item in items}, width, thread, compact, short_weekly)
    segments = [fields[item] for item in items if fields.get(item)]
    if not segments:
        return None
    return row([segments[0], *(row(["·", segment]) for segment in segments[1:])], wrap=True)


if __name__ == "__main__":
    json.dump(render(json.load(sys.stdin)), sys.stdout, ensure_ascii=False)
PYTHON
