#!/usr/bin/env python3
"""Read-only bridge and CLI helper delegating native .so clash analysis to android-sdk-toolkit so-clash."""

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

SUPPORTED_ABIS = frozenset({"arm64-v8a", "x86_64", "armeabi-v7a", "x86"})
MAX_INPUTS = 100
MAX_ALLOW_NEEDED = 100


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
        "tool": "so-clash",
        "status": "unable",
        "exit_code": 2,
        "error": safe_msg,
        "summary": {
            "input_count": 0,
            "source_count": 0,
            "abis": [],
            "library_entry_count": 0,
            "finding_count": 0,
            "blocking_finding_count": 0,
            "safe_pick_first_count": 0,
            "rule_counts": {"SC101": 0, "SC102": 0, "SC201": 0, "SC202": 0, "SC203": 0},
        },
        "inputs": [],
        "findings": [],
        "safe_pick_firsts": [],
        "abi_matrix": {},
        "summary_markdown": f"# so-clash Native Library Report [UNABLE]\n\n- Error: {safe_msg}\n",
        "boundaries": {
            "static_analysis_only": True,
            "code_executed": False,
            "network_used": False,
            "inputs_modified": False,
            "host_paths_redacted": True,
            "stl_detection_is_heuristic": True,
            "runtime_linking_verified": False,
            "device_verified": False,
        },
    }


def _check_path_arg(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty path string.")
    if ".." in Path(value).parts:
        raise ValueError(f"{label} must not contain parent '..' segments.")
    return value


def check_so_clash_report(
    *,
    inputs: list[str] | None = None,
    abis: list[str] | None = None,
    allow_needed: list[str] | None = None,
    toolkit_root: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """Delegate read-only native .so clash analysis to ANDROID_SDK_TOOLKIT_ROOT's so-clash CLI.

    Always returns (exit_code, report_dict) following the three-state contract:
    0 = clean, 1 = clash, 2 = unable (including missing or older Toolkit checkouts).
    """
    if not isinstance(inputs, list) or not inputs:
        return 2, unable_report("Provide at least one .aar, .apk, .aab, or directory path in inputs.")
    if len(inputs) > MAX_INPUTS:
        return 2, unable_report(f"At most {MAX_INPUTS} input paths are allowed.")

    try:
        safe_inputs = [_check_path_arg(item, f"inputs[{idx}]") for idx, item in enumerate(inputs)]
    except ValueError as exc:
        return 2, unable_report(str(exc))

    safe_abis: list[str] = []
    if abis is not None:
        if not isinstance(abis, list):
            return 2, unable_report("abis must be a list of Android ABI strings.")
        for item in abis:
            if not isinstance(item, str) or item not in SUPPORTED_ABIS:
                return 2, unable_report(
                    f"Unsupported ABI filter value: {redact_host_paths(repr(item))}. "
                    f"Supported: {', '.join(sorted(SUPPORTED_ABIS))}."
                )
            safe_abis.append(item)

    safe_allow: list[str] = []
    if allow_needed is not None:
        if not isinstance(allow_needed, list) or len(allow_needed) > MAX_ALLOW_NEEDED:
            return 2, unable_report(
                f"allow_needed must be a list of at most {MAX_ALLOW_NEEDED} library basenames."
            )
        for item in allow_needed:
            if not isinstance(item, str):
                return 2, unable_report("allow_needed entries must be strings.")
            cleaned = item.strip()
            if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
                return 2, unable_report(
                    f"Invalid allow_needed library basename: {redact_host_paths(repr(item))}."
                )
            safe_allow.append(cleaned)

    resolved_root = (
        toolkit_root
        if toolkit_root is not None
        else os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")
    )
    if not resolved_root:
        return 2, unable_report(
            "Configure ANDROID_SDK_TOOLKIT_ROOT with an android-sdk-toolkit v0.18.0+ checkout "
            "containing skills/so-clash/scripts/so_clash.py."
        )

    checker = Path(resolved_root).resolve() / "skills/so-clash/scripts/so_clash.py"
    if not checker.is_file():
        return 2, unable_report(
            "ANDROID_SDK_TOOLKIT_ROOT does not contain skills/so-clash/scripts/so_clash.py "
            "(requires android-sdk-toolkit v0.18.0+)."
        )

    options = ["--format=json"]
    for abi in safe_abis:
        options.append(f"--abi={abi}")
    for lib in safe_allow:
        options.append(f"--allow-needed={lib}")

    command = [sys.executable, "-I", "-B", str(checker), *options, "--", *safe_inputs]

    try:
        completed = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 2, unable_report(
            "Toolkit so-clash could not finish within the timeout; check setup or reduce scan inputs."
        )

    try:
        report = json.loads(completed.stdout.decode("utf-8"))
    except (ValueError, UnicodeError):
        detail = redact_host_paths(
            completed.stderr.decode("utf-8", errors="replace").strip()[:500]
        )
        return 2, unable_report(
            "Toolkit so-clash returned no valid JSON; check ANDROID_SDK_TOOLKIT_ROOT revision."
            + (f" ({detail})" if detail else "")
        )

    if (
        not isinstance(report, dict)
        or report.get("schema_version") != 1
        or report.get("tool") != "so-clash"
        or {"clean": 0, "clash": 1, "unable": 2}.get(report.get("status")) != completed.returncode
        or report.get("exit_code") != completed.returncode
        or not isinstance(report.get("summary"), dict)
        or not isinstance(report.get("inputs"), list)
        or not isinstance(report.get("findings"), list)
        or not isinstance(report.get("safe_pick_firsts"), list)
        or not isinstance(report.get("abi_matrix"), dict)
        or not isinstance(report.get("summary_markdown"), str)
    ):
        return 2, unable_report(
            "Incompatible Toolkit so-clash report; check ANDROID_SDK_TOOLKIT_ROOT revision."
        )

    return completed.returncode, report


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass
    parser = argparse.ArgumentParser(
        description="Read-only CLI helper delegating to android-sdk-toolkit so-clash."
    )
    parser.add_argument(
        "inputs",
        nargs="*",
        help="One or more .aar, .apk, .aab archives or native library directories.",
    )
    parser.add_argument(
        "--abi",
        action="append",
        default=None,
        help="Optional ABI filter (arm64-v8a, x86_64, armeabi-v7a, x86). Repeatable.",
    )
    parser.add_argument(
        "--allow-needed",
        action="append",
        default=None,
        help="Optional extra DT_NEEDED library basename allowed without bundling. Repeatable.",
    )
    args = parser.parse_args(argv)

    code, report = check_so_clash_report(
        inputs=args.inputs,
        abis=args.abi,
        allow_needed=args.allow_needed,
    )
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
