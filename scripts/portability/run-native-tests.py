"""Run selected tests from the patched source using the native toolchain."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


TUI_TESTS = (
    "local_file_click_targets_preserve_editor_locations",
    "local_html_click_targets_preserve_browser_fragments",
    "single_row_scrolling_crosses_an_entry_separator_in_both_directions",
    "hidden_goal_shortcuts_emit_the_matching_goal_events",
    "live_app_server_retry_status_keeps_compact_header",
    "semantic_statusline_action_is_hit_tested_without_matching_plain_text",
    "statusline_goal_is_opt_in_and_matches_the_displayed_thread",
    "task_panel_wheel_scrolls_only_inside_panel_and_keeps_header_fixed",
    "restored_plan_updates_task_panel_without_replaying_history_and_empty_plan_clears_it",
)
HISTORY_TESTS = (
    "latest_plan_snapshot_is_restored_after_compaction",
    "latest_successful_plan_call_is_restored_after_compaction",
    "update_plan_scan_does_not_inherit_a_parent_plan",
)


def run_tests(source, package, names, env):
    command = ["cargo", "test", "--locked", "-p", package, "--lib", "--"]
    output = subprocess.check_output([*command, "--list"], cwd=source, env=env, text=True)
    tests = [line.removesuffix(": test") for line in output.splitlines() if line.endswith(": test")]
    selected = []
    for name in names:
        matches = [test for test in tests if test.rsplit("::", 1)[-1] == name]
        if len(matches) != 1:
            raise RuntimeError(f"Expected exactly one {package} test named {name}: {matches}")
        selected.extend(matches)
    subprocess.run([*command, "--exact", *selected], cwd=source, env=env, check=True)


def main():
    source = Path(sys.argv[1]).resolve() / "codex-rs"
    subprocess.run(["rustc", "-vV"], cwd=source, check=True)
    with TemporaryDirectory(prefix="cct-native-") as temporary:
        env = os.environ.copy()
        tui_tests = TUI_TESTS
        if sys.platform == "win32":
            test_code = Path(__file__).with_name("windows-editor-test.rs").read_text(encoding="utf-8")
            with (source / "tui/src/terminal_hyperlinks.rs").open("a", encoding="utf-8") as target:
                target.write("\n" + test_code)
            shim_dir = Path(temporary)
            (shim_dir / "code.cmd").write_text('@echo off\n> "%CCT_EDITOR_CAPTURE%" echo %*\n')
            env["PATH"] = str(shim_dir) + os.pathsep + env["PATH"]
            env["CCT_EDITOR_CAPTURE"] = str(shim_dir / "editor-args.txt")
            tui_tests += ("windows_code_cmd_opens_files_and_editor_positions",)
        run_tests(source, "codex-tui", tui_tests, env)
        run_tests(source, "codex-thread-store", HISTORY_TESTS, env)


if __name__ == "__main__":
    main()
