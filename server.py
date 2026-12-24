import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations


CHECKER = Path(__file__).resolve().parent / "vendor/apk-page-size-check/scripts/check_apk.py"
_BRIDGE_SPEC = importlib.util.spec_from_file_location(
    "distill_gradle_failure_bridge",
    Path(__file__).resolve().parent / "scripts/distill_gradle_failure.py",
)
assert _BRIDGE_SPEC is not None and _BRIDGE_SPEC.loader is not None
_BRIDGE = importlib.util.module_from_spec(_BRIDGE_SPEC)
_BRIDGE_SPEC.loader.exec_module(_BRIDGE)
distill_gradle_failure_report = _BRIDGE.distill_gradle_failure_report

_GHOST_BRIDGE_SPEC = importlib.util.spec_from_file_location(
    "attribute_16kb_ghost_deps_bridge",
    Path(__file__).resolve().parent / "scripts/attribute_16kb_ghost_deps.py",
)
assert _GHOST_BRIDGE_SPEC is not None and _GHOST_BRIDGE_SPEC.loader is not None
_GHOST_BRIDGE = importlib.util.module_from_spec(_GHOST_BRIDGE_SPEC)
_GHOST_BRIDGE_SPEC.loader.exec_module(_GHOST_BRIDGE)
attribute_16kb_ghost_deps_report = _GHOST_BRIDGE.attribute_16kb_ghost_deps_report

_SO_CLASH_BRIDGE_SPEC = importlib.util.spec_from_file_location(
    "check_so_clash_bridge",
    Path(__file__).resolve().parent / "scripts/check_so_clash.py",
)
assert _SO_CLASH_BRIDGE_SPEC is not None and _SO_CLASH_BRIDGE_SPEC.loader is not None
_SO_CLASH_BRIDGE = importlib.util.module_from_spec(_SO_CLASH_BRIDGE_SPEC)
_SO_CLASH_BRIDGE_SPEC.loader.exec_module(_SO_CLASH_BRIDGE)
check_so_clash_report = _SO_CLASH_BRIDGE.check_so_clash_report

_KMP_16KB_BRIDGE_SPEC = importlib.util.spec_from_file_location(
    "check_kmp_16kb_bridge",
    Path(__file__).resolve().parent / "scripts/check_kmp_16kb.py",
)
assert _KMP_16KB_BRIDGE_SPEC is not None and _KMP_16KB_BRIDGE_SPEC.loader is not None
_KMP_16KB_BRIDGE = importlib.util.module_from_spec(_KMP_16KB_BRIDGE_SPEC)
_KMP_16KB_BRIDGE_SPEC.loader.exec_module(_KMP_16KB_BRIDGE)
check_kmp_16kb_report = _KMP_16KB_BRIDGE.check_kmp_16kb_report

TOOLKIT_ROOT = os.environ.get("ANDROID_SDK_TOOLKIT_ROOT")
mcp = MCPServer("android-mcp-inspector", version="0.7.0")


@dataclass
class InspectionResult:
    exit_code: int
    report: dict[str, Any]


@dataclass
class RemediationResult:
    exit_code: int
    report: dict[str, Any]
    patch_previews: list[dict[str, str]]


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def inspect_apk_16kb(
    apk_path: str, aar_manifest: str | None = None, native_provenance: str | None = None,
) -> InspectionResult:
    """Inspect 16 KB Android ELF and ZIP alignment in an APK you are authorized to inspect.

    Supply the local APK path and, optionally, the same-build AAR manifest and
    native provenance JSON paths. Native provenance requires the AAR manifest.
    The result includes the checker's exit code and complete JSON report.
    """
    command = [sys.executable, "-I", str(CHECKER)]
    if aar_manifest is not None:
        command.append(f"--aar-manifest={aar_manifest}")
    if native_provenance is not None:
        command.append(f"--native-provenance={native_provenance}")

    # Treat a switch-like APK path as a positional argument.
    completed = subprocess.run(
        [*command, "--", apk_path], stdin=subprocess.DEVNULL, capture_output=True,
    )
    return InspectionResult(exit_code=completed.returncode, report=json.loads(completed.stdout))


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def inspect_android_project_16kb(
    project_root: str, expected_abis: list[str] | None = None,
    source_files: list[str] | None = None,
) -> InspectionResult:
    """Inspect local Android/UTS AARs with the configured Android SDK Toolkit.

    Read-only: no builds, downloads, patches or output files. Optional source_files
    are project-relative C/C++ files for advisory hints, not defect/runtime proof.
    AAR checks do not prove APK ZIP alignment or device behavior. no_matches is
    distinct from pass; elf64_count=0 means no 64-bit alignment was evaluated.
    Returns the complete CLI JSON and exit code, including invalid inputs.
    """
    if not TOOLKIT_ROOT:
        raise ToolError("Configure ANDROID_SDK_TOOLKIT_ROOT with the compatible Toolkit checkout.")
    checker = Path(TOOLKIT_ROOT).resolve() / "skills/android-project-check/scripts/check_project.py"
    if not checker.is_file():
        raise ToolError("ANDROID_SDK_TOOLKIT_ROOT does not contain the project scanner.")
    options = [f"--expect-abi={abi}" for abi in expected_abis or []]
    options += [f"--source-file={name}" for name in source_files or []]
    try:
        completed = subprocess.run(
            [sys.executable, "-I", "-B", str(checker), *options, "--", project_root],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ToolError("Toolkit project scanner could not finish; check setup or reduce scan inputs.") from error
    try:
        report = json.loads(completed.stdout)
    except (ValueError, UnicodeError) as error:
        raise ToolError("Toolkit project scanner returned no valid JSON; check setup and arguments. "
                           + completed.stderr.decode("utf-8", errors="replace")[:2000]) from error
    if (not isinstance(report, dict)
            or {"pass": 0, "fail": 1, "invalid": 2, "no_matches": 3}.get(report.get("status")) != completed.returncode
            or (source_files and "source_advisories" not in report)):
        raise ToolError("Incompatible Toolkit project report; check ANDROID_SDK_TOOLKIT_ROOT revision.")
    return InspectionResult(exit_code=completed.returncode, report=report)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def plan_android_16kb_remediation(
    artifact_path: str, aars: list[str] | None = None,
    aar_manifest: str | None = None, source_map: str | None = None,
) -> RemediationResult:
    """Plan APK/AAB native-library remediation using an explicitly configured Toolkit.

    Inputs stay unchanged. Optional AAR/dependency/source evidence supports bounded
    attribution, not source authenticity. Reports are generated in a private temporary
    directory and patch text is returned for review, never applied. AAB inspection
    does not establish final APK packaging or device compatibility.
    """
    if not TOOLKIT_ROOT:
        raise ToolError("Configure ANDROID_SDK_TOOLKIT_ROOT with the compatible Toolkit checkout.")
    checker = Path(TOOLKIT_ROOT).resolve() / "skills/apk-page-size-check/scripts/pageguard.py"
    if not checker.is_file():
        raise ToolError("ANDROID_SDK_TOOLKIT_ROOT does not contain the PageGuard planner.")
    if len(aars or []) > 100:
        raise ToolError("At most 100 candidate AAR paths are allowed.")
    options = [f"--aar={path}" for path in aars or []]
    if aar_manifest is not None:
        options.append(f"--aar-manifest={aar_manifest}")
    if source_map is not None:
        options.append(f"--source-map={source_map}")
    with tempfile.TemporaryDirectory(prefix="pageguard plan ") as temporary:
        output = Path(temporary) / "report"
        try:
            completed = subprocess.run(
                [sys.executable, "-I", "-B", str(checker), *options,
                 f"--output-dir={output}", "--", artifact_path],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ToolError("Toolkit PageGuard planner could not finish; check setup or reduce inputs.") from error
        try:
            report = json.loads(completed.stdout)
        except (ValueError, UnicodeError) as error:
            raise ToolError("Toolkit PageGuard planner returned no valid JSON; check setup and arguments.") from error
        if (not isinstance(report, dict) or report.get("schema_version") != 1
                or report.get("tool") != "pageguard"
                or {"pass": 0, "fail": 1, "invalid": 2, "not_applicable": 3}.get(report.get("status")) != completed.returncode):
            raise ToolError("Incompatible Toolkit PageGuard report; check ANDROID_SDK_TOOLKIT_ROOT revision.")
        patches = report.get("patches", [])
        if not isinstance(patches, list) or len(patches) > 100:
            raise ToolError("Incompatible Toolkit PageGuard patch list.")
        previews = []
        for patch in patches:
            if not isinstance(patch, dict) or patch.get("status") != "patch_generated":
                raise ToolError("Incompatible Toolkit PageGuard patch entry.")
            name = patch.get("path")
            if not isinstance(name, str) or not re.fullmatch(r"cmake-[0-9]{3}\.patch", name):
                raise ToolError("Incompatible Toolkit PageGuard patch filename.")
            path = output / name
            try:
                if path.is_symlink() or not path.is_file() or path.stat().st_size > 256 * 1024:
                    raise ToolError("Toolkit PageGuard patch is missing or exceeds the preview limit.")
                previews.append({"path": name, "diff": path.read_text(encoding="utf-8")})
            except (OSError, UnicodeError) as error:
                raise ToolError("Toolkit PageGuard patch could not be read.") from error
        return RemediationResult(exit_code=completed.returncode, report=report, patch_previews=previews)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def distill_gradle_failure(
    log_path: str | None = None,
    log_text: str | None = None,
    project_root: str | None = None,
    previous_fingerprint: str | None = None,
    max_brief_lines: int = 25,
) -> InspectionResult:
    """Distill noisy Gradle, NDK/CMake, Clang/ld.lld, Kotlin/KSP, or logcat failures.

    Read-only: static log and project config analysis only; never executes Gradle,
    CMake, or adb and never modifies project files. Supply exactly one of log_path
    or log_text, plus optional project_root for file:line correlation and
    previous_fingerprint for loop detection. Returns exit_code (0=clean, 1=failed,
    2=unable) and the complete gradle-lens JSON report, degrading gracefully to
    status="unable" if ANDROID_SDK_TOOLKIT_ROOT is missing or older than v0.16.0.
    """
    code, report = distill_gradle_failure_report(
        log_path=log_path,
        log_text=log_text,
        project_root=project_root,
        previous_fingerprint=previous_fingerprint,
        max_brief_lines=max_brief_lines,
        toolkit_root=os.environ.get("ANDROID_SDK_TOOLKIT_ROOT") or TOOLKIT_ROOT,
    )
    return InspectionResult(exit_code=code, report=report)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def attribute_16kb_ghost_deps(
    artifact_path: str | None = None,
    page_size_report_path: str | None = None,
    deps_path: str | None = None,
    gradle_cache_dir: str | None = None,
    aar_dir: str | None = None,
    project_root: str | None = None,
) -> InspectionResult:
    """Attribute unaligned 4 KB 64-bit .so ghost dependencies and check local cache upgrades.

    Read-only: static offline ELF64/ZIP, local Gradle cache/AAR, dependency tree,
    and project config analysis only; never runs Gradle, downloads artifacts, or
    modifies files. Supply exactly one of artifact_path (.apk/.aab) or
    page_size_report_path (check_apk.py JSON), plus optional deps_path,
    gradle_cache_dir, aar_dir, and project_root. Returns exit_code (0=aligned,
    1=unaligned, 2=unable) and the structured ghost-16k JSON report containing
    unaligned_so_count, attributions[] (so_path, owner_coordinate,
    dependency_chain, project_declaration, local_cache_upgrade), and
    summary_markdown. Degrades gracefully to status="unable" if
    ANDROID_SDK_TOOLKIT_ROOT is missing or older than v0.17.0.
    """
    code, report = attribute_16kb_ghost_deps_report(
        artifact_path=artifact_path,
        page_size_report_path=page_size_report_path,
        deps_path=deps_path,
        gradle_cache_dir=gradle_cache_dir,
        aar_dir=aar_dir,
        project_root=project_root,
        toolkit_root=os.environ.get("ANDROID_SDK_TOOLKIT_ROOT") or TOOLKIT_ROOT,
    )
    return InspectionResult(exit_code=code, report=report)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def check_so_clash(
    inputs: list[str],
    abis: list[str] | None = None,
    allow_needed: list[str] | None = None,
) -> InspectionResult:
    """Detect native .so clashes, unsafe pickFirsts, STL mixing, missing DT_NEEDED, and symbol collisions.

    Read-only: pure static ELF64/ELF32 and archive inspection only; never executes
    native code, downloads files, or modifies inputs. Supply one or more .aar, .apk,
    .aab archives or native library directories in inputs, plus optional abis filter
    and allow_needed basenames. Returns exit_code (0=clean, 1=clash, 2=unable) and
    the structured so-clash JSON report (summary, findings for SC101/SC102/SC201/SC202/SC203,
    safe_pick_firsts, abi_matrix, summary_markdown). Degrades gracefully to
    status="unable" if ANDROID_SDK_TOOLKIT_ROOT is missing or older than v0.18.0.
    """
    code, report = check_so_clash_report(
        inputs=inputs,
        abis=abis,
        allow_needed=allow_needed,
        toolkit_root=os.environ.get("ANDROID_SDK_TOOLKIT_ROOT") or TOOLKIT_ROOT,
    )
    return InspectionResult(exit_code=code, report=report)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def check_kmp_16kb(
    project_dir: str | None = None,
    aab_path: str | None = None,
    aar_paths: list[str] | None = None,
    so_dirs: list[str] | None = None,
    fail_on: str | None = None,
) -> InspectionResult:
    """Audit AGP 9.0 + Kotlin Multiplatform projects, native ELF64 .so files, and .aab BundleConfig.pb for 16 KB readiness.

    Read-only: pure static Gradle/TOML/cinterop/CMake, ELF64 PT_LOAD, ZIP layout,
    and binary protobuf BundleConfig.pb inspection only; never executes Gradle,
    CMake, or native code, makes no network calls, and never modifies inputs.
    Supply at least one of project_dir, aab_path, aar_paths, or so_dirs, plus
    optional fail_on threshold ("high", "medium", or "low"). Returns exit_code
    (0=clean, 1=blocked, 2=unable) and the structured kmp-16k JSON report with
    redacted host paths (<USER_HOME>) and secrets (<REDACTED_SECRET>), decoded
    bundle_config, summary counts, and rule findings (KM101-KM303). Degrades
    gracefully to status="unable" if ANDROID_SDK_TOOLKIT_ROOT is missing or
    older than v0.19.0.
    """
    code, report = check_kmp_16kb_report(
        project_dir=project_dir,
        aab_path=aab_path,
        aar_paths=aar_paths,
        so_dirs=so_dirs,
        fail_on=fail_on,
        toolkit_root=os.environ.get("ANDROID_SDK_TOOLKIT_ROOT") or TOOLKIT_ROOT,
    )
    return InspectionResult(exit_code=code, report=report)


if __name__ == "__main__":
    mcp.run(transport="stdio")
