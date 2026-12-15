#!/usr/bin/env python3
"""Read-only bridge and CLI helper delegating Gradle/logcat distillation to android-sdk-toolkit gradle-lens."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any


MAX_LOG_TEXT_BYTES = 16 * 1024 * 1024


def unable_report(message: str) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tool": "gradle-lens",
        "status": "unable",
        "error": message,
        "boundaries": {
            "static_log_analysis_only": True,
            "gradle_executed": False,
            "project_files_modified": False,
            "host_paths_redacted": True,
        },
    }


def distill_gradle_failure_report(
    *,
    log_path: str | None = None,
    log_text: str | None = None,
    project_root: str | None = None,
    previous_fingerprint: str | None = None,
    max_brief_lines: int = 25,
    toolkit_root: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """Delegate read-only log distillation to ANDROID_SDK_TOOLKIT_ROOT's gradle-lens CLI.

    Always returns (exit_code, report_dict) following the three-state contract:
    0 = clean, 1 = failed, 2 = unable (including missing or older Toolkit checkouts).
    """
    if (log_path is None and log_text is None) or (log_path is not None and log_text is not None):
        return 2, unable_report("Provide exactly one of log_path or log_text.")

    if not isinstance(max_brief_lines, int) or isinstance(max_brief_lines, bool):
        return 2, unable_report("max_brief_lines must be an integer between 10 and 60.")

    resolved_root = toolkit_root if toolkit_root is not None else os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")
    if not resolved_root:
        return 2, unable_report(
            "Configure ANDROID_SDK_TOOLKIT_ROOT with an android-sdk-toolkit v0.16.0+ checkout "
            "containing skills/gradle-lens/scripts/gradle_lens.py."
        )

    checker = Path(resolved_root).resolve() / "skills/gradle-lens/scripts/gradle_lens.py"
    if not checker.is_file():
        return 2, unable_report(
            "ANDROID_SDK_TOOLKIT_ROOT does not contain skills/gradle-lens/scripts/gradle_lens.py "
            "(requires android-sdk-toolkit v0.16.0+)."
        )

    options = ["--format=json", f"--max-brief-lines={max_brief_lines}"]
    if project_root is not None:
        options.append(f"--project={project_root}")
    if previous_fingerprint is not None:
        options.append(f"--previous-fingerprint={previous_fingerprint}")

    stdin_bytes: bytes | None = None
    if log_text is not None:
        stdin_bytes = log_text.encode("utf-8")
        if len(stdin_bytes) > MAX_LOG_TEXT_BYTES:
            return 2, unable_report(f"log_text exceeds size limit ({MAX_LOG_TEXT_BYTES} bytes).")
        command = [sys.executable, "-I", "-B", str(checker), *options, "-"]
    else:
        command = [sys.executable, "-I", "-B", str(checker), *options, "--", log_path]

    try:
        completed = subprocess.run(
            command,
            input=stdin_bytes,
            stdin=None if stdin_bytes is not None else subprocess.DEVNULL,
            capture_output=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 2, unable_report(
            "Toolkit gradle-lens could not finish within the timeout; check setup or reduce input size."
        )

    try:
        report = json.loads(completed.stdout.decode("utf-8"))
    except (ValueError, UnicodeError):
        detail = completed.stderr.decode("utf-8", errors="replace").strip()[:500]
        return 2, unable_report(
            "Toolkit gradle-lens returned no valid JSON; check ANDROID_SDK_TOOLKIT_ROOT revision."
            + (f" ({detail})" if detail else "")
        )

    if (
        not isinstance(report, dict)
        or report.get("schema_version") != 1
        or report.get("tool") != "gradle-lens"
        or {"clean": 0, "failed": 1, "unable": 2}.get(report.get("status")) != completed.returncode
    ):
        return 2, unable_report(
            "Incompatible Toolkit gradle-lens report; check ANDROID_SDK_TOOLKIT_ROOT revision."
        )

    return completed.returncode, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only CLI helper delegating to android-sdk-toolkit gradle-lens."
    )
    parser.add_argument("log_input", help="Path to build/logcat file, or '-' to read from stdin.")
    parser.add_argument("--project", default=None, help="Optional read-only Android project root.")
    parser.add_argument("--previous-fingerprint", default=None, help="Optional 64-hex prior SHA-256 fingerprint.")
    parser.add_argument("--max-brief-lines", type=int, default=25, help="Max brief lines (10..60).")
    args = parser.parse_args(argv)

    if args.log_input == "-":
        raw = sys.stdin.buffer.read(MAX_LOG_TEXT_BYTES + 1)
        if len(raw) > MAX_LOG_TEXT_BYTES:
            code, report = 2, unable_report(f"Stdin log input exceeds size limit ({MAX_LOG_TEXT_BYTES} bytes).")
        else:
            code, report = distill_gradle_failure_report(
                log_text=raw.decode("utf-8", errors="replace"),
                project_root=args.project,
                previous_fingerprint=args.previous_fingerprint,
                max_brief_lines=args.max_brief_lines,
            )
    else:
        code, report = distill_gradle_failure_report(
            log_path=args.log_input,
            project_root=args.project,
            previous_fingerprint=args.previous_fingerprint,
            max_brief_lines=args.max_brief_lines,
        )

    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
