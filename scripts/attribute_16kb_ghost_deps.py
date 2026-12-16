#!/usr/bin/env python3
"""Read-only bridge and CLI helper delegating 16 KB ghost-dependency attribution to android-sdk-toolkit ghost-16k."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any


WIN_USER_PATH_RE = re.compile(
    r"(?i)(?:file:///)?[A-Za-z]:[/\\]Users[/\\][^/\\\s\"':,;()\[\]{}<>|]+"
)
MAC_USER_PATH_RE = re.compile(r"(?:file://)?/Users/[^/\s\"':,;()\[\]{}<>|]+")
LINUX_USER_PATH_RE = re.compile(r"(?:file://)?/home/[^/\s\"':,;()\[\]{}<>|]+")


def redact_host_paths(text: str) -> str:
    """Replace local Windows/macOS/Linux user home prefixes with <USER_HOME>."""
    if not text:
        return text
    redacted = WIN_USER_PATH_RE.sub(
        lambda m: (
            "file:///<USER_HOME>"
            if m.group(0).lower().startswith("file:///")
            else "<USER_HOME>"
        ),
        text,
    )
    redacted = MAC_USER_PATH_RE.sub(
        lambda m: (
            "file://<USER_HOME>"
            if m.group(0).startswith("file://")
            else "<USER_HOME>"
        ),
        redacted,
    )
    redacted = LINUX_USER_PATH_RE.sub(
        lambda m: (
            "file://<USER_HOME>"
            if m.group(0).startswith("file://")
            else "<USER_HOME>"
        ),
        redacted,
    )
    return redacted


def unable_report(message: str) -> dict[str, Any]:
    safe_msg = redact_host_paths(message)
    return {
        "schema_version": 1,
        "tool": "ghost-16k",
        "status": "unable",
        "page_size": 16384,
        "error": safe_msg,
        "unaligned_so_count": 0,
        "attributions": [],
        "summary_markdown": f"# Ghost-16K Attribution Report [UNABLE]\n- Error: {safe_msg}\n",
        "boundaries": {
            "static_analysis_only": True,
            "gradle_executed": False,
            "network_used": False,
            "project_files_modified": False,
            "host_paths_redacted": True,
        },
    }


def _check_path_arg(value: str | None, label: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty path string.")
    if ".." in Path(value).parts:
        raise ValueError(f"{label} must not contain parent '..' segments.")
    return value


def attribute_16kb_ghost_deps_report(
    *,
    artifact_path: str | None = None,
    page_size_report_path: str | None = None,
    deps_path: str | None = None,
    gradle_cache_dir: str | None = None,
    aar_dir: str | None = None,
    project_root: str | None = None,
    toolkit_root: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """Delegate read-only 16 KB ghost-dependency attribution to ANDROID_SDK_TOOLKIT_ROOT's ghost-16k CLI.

    Always returns (exit_code, report_dict) following the three-state contract:
    0 = aligned, 1 = unaligned, 2 = unable (including missing or older Toolkit checkouts).
    """
    if (artifact_path is None and page_size_report_path is None) or (
        artifact_path is not None and page_size_report_path is not None
    ):
        return 2, unable_report(
            "Provide exactly one of artifact_path or page_size_report_path."
        )

    try:
        safe_artifact = _check_path_arg(artifact_path, "artifact_path")
        safe_report = _check_path_arg(page_size_report_path, "page_size_report_path")
        safe_deps = _check_path_arg(deps_path, "deps_path")
        safe_cache = _check_path_arg(gradle_cache_dir, "gradle_cache_dir")
        safe_aar_dir = _check_path_arg(aar_dir, "aar_dir")
        safe_project = _check_path_arg(project_root, "project_root")
    except ValueError as exc:
        return 2, unable_report(str(exc))

    resolved_root = (
        toolkit_root
        if toolkit_root is not None
        else os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")
    )
    if not resolved_root:
        return 2, unable_report(
            "Configure ANDROID_SDK_TOOLKIT_ROOT with an android-sdk-toolkit v0.17.0+ checkout "
            "containing skills/ghost-16k/scripts/ghost_16k.py."
        )

    checker = Path(resolved_root).resolve() / "skills/ghost-16k/scripts/ghost_16k.py"
    if not checker.is_file():
        return 2, unable_report(
            "ANDROID_SDK_TOOLKIT_ROOT does not contain skills/ghost-16k/scripts/ghost_16k.py "
            "(requires android-sdk-toolkit v0.17.0+)."
        )

    options = ["--format=json"]
    if safe_report is not None:
        options.append(f"--page-size-report={safe_report}")
    if safe_deps is not None:
        options.append(f"--deps={safe_deps}")
    if safe_cache is not None:
        options.append(f"--gradle-cache={safe_cache}")
    if safe_aar_dir is not None:
        options.append(f"--aar-dir={safe_aar_dir}")
    if safe_project is not None:
        options.append(f"--project={safe_project}")

    command = [sys.executable, "-I", "-B", str(checker), *options]
    if safe_artifact is not None:
        command.extend(["--", safe_artifact])

    try:
        completed = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 2, unable_report(
            "Toolkit ghost-16k could not finish within the timeout; check setup or reduce scan inputs."
        )

    try:
        report = json.loads(completed.stdout.decode("utf-8"))
    except (ValueError, UnicodeError):
        detail = redact_host_paths(
            completed.stderr.decode("utf-8", errors="replace").strip()[:500]
        )
        return 2, unable_report(
            "Toolkit ghost-16k returned no valid JSON; check ANDROID_SDK_TOOLKIT_ROOT revision."
            + (f" ({detail})" if detail else "")
        )

    if (
        not isinstance(report, dict)
        or report.get("schema_version") != 1
        or report.get("tool") != "ghost-16k"
        or {"aligned": 0, "unaligned": 1, "unable": 2}.get(report.get("status"))
        != completed.returncode
        or not isinstance(report.get("unaligned_so_count"), int)
        or not isinstance(report.get("attributions"), list)
        or not isinstance(report.get("summary_markdown"), str)
    ):
        return 2, unable_report(
            "Incompatible Toolkit ghost-16k report; check ANDROID_SDK_TOOLKIT_ROOT revision."
        )

    return completed.returncode, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only CLI helper delegating to android-sdk-toolkit ghost-16k."
    )
    parser.add_argument(
        "artifact",
        nargs="?",
        default=None,
        help="Optional path to target .apk or .aab archive.",
    )
    parser.add_argument(
        "--page-size-report",
        default=None,
        help="Optional JSON report from apk-page-size-check/scripts/check_apk.py.",
    )
    parser.add_argument(
        "--deps",
        default=None,
        help="Optional `./gradlew :app:dependencies` output or `gradle.lockfile`.",
    )
    parser.add_argument(
        "--gradle-cache",
        default=None,
        help="Optional read-only Gradle cache root.",
    )
    parser.add_argument(
        "--aar-dir",
        default=None,
        help="Optional read-only directory containing .aar files.",
    )
    parser.add_argument(
        "--project",
        default=None,
        help="Optional read-only Android project root.",
    )
    args = parser.parse_args(argv)

    code, report = attribute_16kb_ghost_deps_report(
        artifact_path=args.artifact,
        page_size_report_path=args.page_size_report,
        deps_path=args.deps,
        gradle_cache_dir=args.gradle_cache,
        aar_dir=args.aar_dir,
        project_root=args.project,
    )
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
