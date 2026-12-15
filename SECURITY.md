# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| `0.4.x` (preview) | Yes |
| `0.3.x` | Yes |
| `< 0.3.0` | No |

## Scope Boundaries

`android-mcp-inspector` runs a local stdio Model Context Protocol (MCP) server (`server.py`) exposing read-only inspection and diagnostic tools (`inspect_apk_16kb`, `inspect_android_project_16kb`, `plan_android_16kb_remediation`, and `distill_gradle_failure`) backed by the bundled `apk-page-size-check` checker and an explicitly configured external `ANDROID_SDK_TOOLKIT_ROOT` checkout.

- **Read-only & offline scope**: Every exposed MCP tool is annotated `read_only_hint=True, open_world_hint=False`. The server never executes Gradle, CMake, `adb`, or untrusted native `.so` code, never clones/installs/downloads external repositories, and never modifies project files or auto-applies patches.
- **Bounded temporary outputs & redaction**: `plan_android_16kb_remediation` writes previews only to a private temporary directory cleaned up immediately after each call. `distill_gradle_failure` delegates to `android-sdk-toolkit`'s `gradle-lens` and redacts local host user-home paths (`<USER_HOME>`) from distilled reports.

## Reporting a Vulnerability

If you discover a security issue (for example, command/argument injection across MCP-to-subprocess boundaries, path traversal or symlink bypass in inspection inputs, unbounded memory consumption on crafted archives or build logs, or unintended file writes outside private temporary directories), please report it privately via GitHub Security Advisories on `LeeJUNhao791/android-mcp-inspector` rather than opening a public issue.

**Do not attach** private signing keystores, proprietary vendor AARs or APKs, credentials, or unredacted local host paths.

Please include:
- A minimal synthetic reproduction case (or MCP JSON tool-call payload).
- The Python version, OS, `mcp` SDK version, and configured `ANDROID_SDK_TOOLKIT_ROOT` revision.
- Observed behavior vs. expected behavior.
