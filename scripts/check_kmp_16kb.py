#!/usr/bin/env python3
"""Read-only bridge and CLI helper delegating AGP 9.0 + KMP + .aab 16 KB checks to android-sdk-toolkit kmp-16k."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any


ALL_RULES: tuple[str, ...] = (
    "KM101",
    "KM102",
    "KM103",
    "KM201",
    "KM202",
    "KM301",
    "KM302",
    "KM303",
)

MAX_EXTRA_INPUTS = 100
VALID_FAIL_ON: tuple[str, ...] = ("high", "medium", "low")
SEVERITY_RANK: dict[str, int] = {"low": 1, "medium": 2, "high": 3}

WIN_USER_PATH_RE = re.compile(
    r"(?i)(?:file:///)?[A-Za-z]:[/\\]Users[/\\][^/\\\s\"':,;()\[\]{}<>|]+"
)
MAC_USER_PATH_RE = re.compile(r"(?:file://)?/Users/[^/\s\"':,;()\[\]{}<>|]+")
LINUX_USER_PATH_RE = re.compile(r"(?:file://)?/home/[^/\s\"':,;()\[\]{}<>|]+")

SECRET_TOKEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/\-]{12,}=*"),
)
URL_CRED_RE = re.compile(r"(?i)(https?://)([^/\s:@]+:[^/\s@]+)@")
SECRET_KV_RE = re.compile(
    r"(?i)\b("
    r"(?:store|key|signing|maven|nexus|artifactory|publish|upload|gradle|repo|db|admin)?_?"
    r"(?:password|passwd|secret|token|api_?key|access_?key|private_?key)"
    r"|gpr\.key|ossrhPassword|signing\.password|signing\.secretKeyRingFile"
    r")(\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)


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


def redact_secrets(text: str) -> str:
    """Replace common credentials, tokens, and signing passwords with <REDACTED_SECRET>."""
    if not text:
        return text
    out = URL_CRED_RE.sub(r"\1<REDACTED_SECRET>@", text)
    out = SECRET_KV_RE.sub(r"\1\2<REDACTED_SECRET>", out)
    for pat in SECRET_TOKEN_PATTERNS:
        out = pat.sub("<REDACTED_SECRET>", out)
    return out


def sanitize_text(text: str) -> str:
    """Apply both secret redaction and host-path redaction."""
    return redact_host_paths(redact_secrets(text))


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, dict):
        return {k: _sanitize_value(v) for k, v in value.items()}
    return value


def unable_report(message: str, error_code: str = "E_UNABLE") -> dict[str, Any]:
    safe_msg = sanitize_text(message)
    return {
        "schema_version": 1,
        "tool": "kmp-16k",
        "status": "unable",
        "exit_code": 2,
        "error_code": error_code,
        "error": safe_msg,
        "inputs": {
            "project": None,
            "aab": None,
            "aab_sha256": None,
            "aars": [],
            "so_dirs": [],
        },
        "summary": {
            "project_scanned": False,
            "aab_scanned": False,
            "config_files_scanned": 0,
            "elf64_checked_count": 0,
            "finding_count": 0,
            "blocking_finding_count": 0,
            "rule_counts": {r: 0 for r in ALL_RULES},
        },
        "versions": {"agp": None, "kotlin": None, "ndk": None},
        "bundle_config": None,
        "elf64_libraries": [],
        "findings": [],
        "boundaries": {
            "static_analysis_only": True,
            "code_executed": False,
            "gradle_executed": False,
            "network_used": False,
            "inputs_modified": False,
            "host_paths_redacted": True,
            "secrets_redacted": True,
            "device_verified": False,
        },
        "summary_markdown": (
            "# kmp-16k AGP 9.0 + KMP + 16 KB Delivery Gate [UNABLE]\n\n"
            f"- Error (`{error_code}`): {safe_msg}\n"
        ),
    }


def _check_optional_path_arg(value: Any, label: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty path string.")
    if ".." in Path(value).parts:
        raise ValueError(f"{label} must not contain parent '..' segments.")
    return value


def _check_path_list_arg(values: Any, label: str) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise ValueError(f"{label} must be a list of path strings.")
    result: list[str] = []
    for idx, item in enumerate(values):
        checked = _check_optional_path_arg(item, f"{label}[{idx}]")
        assert checked is not None
        result.append(checked)
    return result


def _render_markdown(report: dict[str, Any]) -> str:
    status_label = str(report["status"]).upper()
    lines = [f"# kmp-16k AGP 9.0 + KMP + 16 KB Delivery Gate [{status_label}]", ""]
    if report["status"] == "unable":
        code = report.get("error_code") or "E_UNABLE"
        lines.append(f"- Error (`{code}`): {report.get('error', 'Unknown error')}")
        return "\n".join(lines) + "\n"

    s = report["summary"]
    rc = s["rule_counts"]
    vers = report["versions"]
    fail_on_suffix = f" | Fail threshold: `{s['fail_on']}`" if s.get("fail_on") else ""
    lines.append(
        f"- Status: **{status_label}** (exit `{report['exit_code']}`) | "
        f"Config files: **{s['config_files_scanned']}** | "
        f"64-bit `.so` checked: **{s['elf64_checked_count']}** | "
        f"Blocking findings: **{s['blocking_finding_count']}**{fail_on_suffix}"
    )
    lines.append(
        f"- Versions: AGP=`{vers['agp'] or 'n/a'}` | Kotlin=`{vers['kotlin'] or 'n/a'}` | "
        f"NDK=`{vers['ndk'] or 'n/a'}`"
    )
    lines.append("- Rules: " + " ".join(f"`{r}={rc.get(r, 0)}`" for r in ALL_RULES))

    bc = report.get("bundle_config")
    if bc:
        unl = bc["uncompress_native_libraries"]
        lines.append("")
        lines.append("## Decoded `BundleConfig.pb` (Pure-Stdlib Protobuf Wire Decoder)")
        lines.append(
            f"- `bundletool.version`: `{bc['bundletool_version'] or 'unspecified'}` | "
            f"`type`: `{bc['bundle_type']}` | "
            f"`uncompress_native_libraries.enabled`: `{str(unl['enabled']).lower()}` | "
            f"`alignment`: `{unl['alignment']}`"
        )

    if not report["findings"]:
        lines.append("")
        lines.append(
            "No blocking AGP 9.0 / KMP plugin conflicts, 16 KB linker/ELF failures, "
            "or `BundleConfig.pb` packaging issues detected."
        )
    else:
        lines.append("")
        lines.append("## Findings")
        for idx, item in enumerate(report["findings"], start=1):
            tag = "BLOCKING" if item.get("blocking") else "INFO"
            lines.append(
                f"{idx}. **[{item['rule']}] ({tag}, {item['severity']})** "
                f"{item['title']} (`{item['location']}`)"
            )
            lines.append(f"   - {item['message']}")
            lines.append(f"   - Action: {item['recommendation']}")

    lines.append("")
    lines.append(
        "- Boundaries: static offline analysis only; zero third-party deps, zero Gradle/native "
        "execution, zero network calls, zero input mutations, host paths (`<USER_HOME>`) and "
        "secrets (`<REDACTED_SECRET>`) redacted. Validate runtime loading on 16 KB Android devices."
    )
    return "\n".join(lines) + "\n"


def _apply_fail_on(report: dict[str, Any], fail_on: str) -> tuple[int, dict[str, Any]]:
    threshold = SEVERITY_RANK[fail_on]
    blocking_count = 0
    for item in report["findings"]:
        if isinstance(item, dict):
            sev = str(item.get("severity", "high")).lower()
            is_blocking = SEVERITY_RANK.get(sev, 3) >= threshold
            item["blocking"] = is_blocking
            if is_blocking:
                blocking_count += 1
    new_code = 1 if blocking_count > 0 else 0
    report["exit_code"] = new_code
    report["status"] = "blocked" if new_code == 1 else "clean"
    report["summary"]["blocking_finding_count"] = blocking_count
    report["summary"]["fail_on"] = fail_on
    report["summary_markdown"] = _render_markdown(report)
    return new_code, report


def check_kmp_16kb_report(
    *,
    project_dir: str | None = None,
    aab_path: str | None = None,
    aar_paths: list[str] | None = None,
    so_dirs: list[str] | None = None,
    fail_on: str | None = None,
    toolkit_root: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """Delegate read-only AGP 9.0 + KMP + .aab BundleConfig.pb analysis to ANDROID_SDK_TOOLKIT_ROOT's kmp-16k CLI.

    Always returns (exit_code, report_dict) following the three-state contract:
    0 = clean, 1 = blocked, 2 = unable (including missing or older Toolkit checkouts).
    """
    try:
        safe_project = _check_optional_path_arg(project_dir, "project_dir")
        safe_aab = _check_optional_path_arg(aab_path, "aab_path")
        safe_aars = _check_path_list_arg(aar_paths, "aar_paths")
        safe_so_dirs = _check_path_list_arg(so_dirs, "so_dirs")
    except ValueError as exc:
        return 2, unable_report(str(exc), error_code="E_INVALID_ARGS")

    if safe_project is None and safe_aab is None and not safe_aars and not safe_so_dirs:
        return 2, unable_report(
            "Provide at least one input: project_dir, aab_path, aar_paths, or so_dirs.",
            error_code="E_INVALID_ARGS",
        )

    if len(safe_aars) + len(safe_so_dirs) > MAX_EXTRA_INPUTS:
        return 2, unable_report(
            f"At most {MAX_EXTRA_INPUTS} extra aar_paths/so_dirs inputs are allowed.",
            error_code="E_INVALID_ARGS",
        )

    normalized_fail_on: str | None = None
    if fail_on is not None:
        if not isinstance(fail_on, str) or fail_on not in VALID_FAIL_ON:
            return 2, unable_report(
                f"Unsupported fail_on threshold: {sanitize_text(repr(fail_on))}. "
                f"Supported: {', '.join(VALID_FAIL_ON)}.",
                error_code="E_INVALID_ARGS",
            )
        normalized_fail_on = fail_on

    resolved_root = (
        toolkit_root
        if toolkit_root is not None
        else os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")
    )
    if not resolved_root:
        return 2, unable_report(
            "Configure ANDROID_SDK_TOOLKIT_ROOT with an android-sdk-toolkit v0.19.0+ checkout "
            "containing skills/kmp-16k/scripts/kmp_16k.py.",
            error_code="E_TOOLKIT_MISSING",
        )

    checker = Path(resolved_root).resolve() / "skills/kmp-16k/scripts/kmp_16k.py"
    if not checker.is_file():
        return 2, unable_report(
            "ANDROID_SDK_TOOLKIT_ROOT does not contain skills/kmp-16k/scripts/kmp_16k.py "
            "(requires android-sdk-toolkit v0.19.0+).",
            error_code="E_TOOLKIT_UNSUPPORTED",
        )

    options = ["--format=json"]
    if safe_aab is not None:
        options.append(f"--aab={safe_aab}")
    for aar in safe_aars:
        options.append(f"--aar={aar}")
    for sdir in safe_so_dirs:
        options.append(f"--so-dir={sdir}")

    command = [sys.executable, "-I", "-B", str(checker), *options]
    if safe_project is not None:
        command.extend(["--", safe_project])

    try:
        completed = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 2, unable_report(
            "Toolkit kmp-16k could not finish within the timeout; check setup or reduce scan inputs.",
            error_code="E_TIMEOUT",
        )

    try:
        report = json.loads(completed.stdout.decode("utf-8"))
    except (ValueError, UnicodeError):
        detail = sanitize_text(
            completed.stderr.decode("utf-8", errors="replace").strip()[:500]
        )
        return 2, unable_report(
            "Toolkit kmp-16k returned no valid JSON; check ANDROID_SDK_TOOLKIT_ROOT revision."
            + (f" ({detail})" if detail else ""),
            error_code="E_INVALID_REPORT",
        )

    if (
        not isinstance(report, dict)
        or report.get("schema_version") != 1
        or report.get("tool") != "kmp-16k"
        or {"clean": 0, "blocked": 1, "unable": 2}.get(report.get("status")) != completed.returncode
        or report.get("exit_code") != completed.returncode
        or not isinstance(report.get("inputs"), dict)
        or not isinstance(report.get("summary"), dict)
        or not isinstance(report["summary"].get("rule_counts"), dict)
        or not isinstance(report.get("versions"), dict)
        or not isinstance(report.get("elf64_libraries"), list)
        or not isinstance(report.get("findings"), list)
        or not isinstance(report.get("boundaries"), dict)
        or not isinstance(report.get("summary_markdown"), str)
    ):
        return 2, unable_report(
            "Incompatible Toolkit kmp-16k report; check ANDROID_SDK_TOOLKIT_ROOT revision.",
            error_code="E_INVALID_REPORT",
        )

    report = _sanitize_value(report)
    if normalized_fail_on is not None and completed.returncode in (0, 1):
        return _apply_fail_on(report, normalized_fail_on)

    return completed.returncode, report


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass
    parser = argparse.ArgumentParser(
        description="Read-only CLI helper delegating to android-sdk-toolkit kmp-16k."
    )
    parser.add_argument(
        "project_dir",
        nargs="?",
        default=None,
        help="Optional KMP/Android project root directory to scan (read-only).",
    )
    parser.add_argument(
        "--aab",
        default=None,
        help="Optional Android App Bundle (.aab) to inspect BundleConfig.pb, ZIP alignment, and ELF64 .so files.",
    )
    parser.add_argument(
        "--aar",
        action="append",
        default=None,
        help="Optional .aar archive(s) to inspect for 64-bit ELF64 PT_LOAD 16 KB alignment. Repeatable.",
    )
    parser.add_argument(
        "--so-dir",
        action="append",
        default=None,
        help="Optional directory containing <abi>/*.so, lib/<abi>/*.so, or jni/<abi>/*.so. Repeatable.",
    )
    parser.add_argument(
        "--fail-on",
        default=None,
        help="Optional severity threshold for blocking exit code 1 (high, medium, low).",
    )
    args = parser.parse_args(argv)

    code, report = check_kmp_16kb_report(
        project_dir=args.project_dir,
        aab_path=args.aab,
        aar_paths=args.aar,
        so_dirs=args.so_dir,
        fail_on=args.fail_on,
    )
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
