# Changelog

Dates are GitHub Release publication dates in UTC.

## [v0.7.0] - 2026-12-24

- Add the read-only `check_kmp_16kb` MCP tool (and matching CLI helper `scripts/check_kmp_16kb.py`), delegating to `android-sdk-toolkit` `v0.19.0` (`6d7beb7715d35f38d54855a468b193b48fc4875a`) `kmp-16k` to audit AGP 9.0 + Kotlin Multiplatform Gradle/TOML/cinterop/CMake configurations, 64-bit ELF `PT_LOAD` alignment, `.aab` ZIP storage/offset alignment, and pure-stdlib binary protobuf `BundleConfig.pb` (`KM101`–`KM303`), with optional `fail_on` (`high|medium|low`) severity gating.
- Validate all path/list/threshold arguments strictly (rejecting `..` path traversal and excess inputs), redact host user paths (`<USER_HOME>`) and credential/signing secrets (`<REDACTED_SECRET>`), enforce zero code/Gradle execution and zero input mutations, and degrade gracefully to `exit_code: 2` / `status: "unable"` if `ANDROID_SDK_TOOLKIT_ROOT` is unset, missing, or older than `v0.19.0` without affecting any existing MCP tools.
- Add bridge and official Python MCP SDK (`mcp==2.3.0`) stdio parity tests (`tests/test_kmp_16kb_bridge.py`, `tests/test_kmp_16kb_stdio.py`) and pin `.github/workflows/ci.yml` to `android-sdk-toolkit` `v0.19.0` (59/59 passing tests across MCP stdio, bridge, portable, and bundled checker suites).
- Add a hash-verified 15-second offline terminal demo GIF (`docs/assets/kmp-16k-mcp-demo.gif`), verbatim redacted transcript (`docs/assets/kmp-16k-mcp-demo-transcript.txt`), `docs/assets/media-manifest.json` provenance, and bilingual MCP tool tables in `README.md` and `README.zh-CN.md`.
- Report `0.7.0` in MCP server initialization metadata.

## v0.6.0 - 2026-12-22

- Promote the preview wave (`v0.4.0-preview.1` `distill_gradle_failure`, `v0.5.0-preview.1` `attribute_16kb_ghost_deps`, and `v0.6.0-preview.1` `check_so_clash`) to stable **v0.6.0**, verified against `android-sdk-toolkit` `v0.18.0` (`da276e7ea0414e01ec52c6bf50e44ae1581cef3a`) with 51/51 passing tests (official Python MCP SDK `mcp==2.3.0` stdio and CLI parity).
- Include hash-verified 15-second offline terminal demo GIFs, sanitized transcripts, and `docs/assets/media-manifest.json` provenance for both `check_so_clash` (`so-clash-mcp-demo.gif`) and `attribute_16kb_ghost_deps` (`ghost-16k-mcp-demo.gif`) in bilingual READMEs.
- Preserve strict read-only/offline guarantees, `<USER_HOME>` path redaction, graceful `exit_code: 2` / `status: "unable"` degradation when `ANDROID_SDK_TOOLKIT_ROOT` is unset or older, and full compatibility with all v0.3.0 tools.
- Report `0.6.0` in MCP server initialization metadata.

## v0.6.0-preview.1 - 2026-12-21

- Add the read-only `check_so_clash` MCP tool (and matching CLI helper `scripts/check_so_clash.py`), delegating to `android-sdk-toolkit` `v0.18.0+` `so-clash` to analyze one or more `.aar`, `.apk`, `.aab` archives or native library directories (`lib/<abi>/*.so` / `jni/<abi>/*.so`) for duplicate `.so` content/ABI drift (`SC101`), identical-SHA-256 safe `pickFirsts` (`SC102`), C++ STL runtime mixing risk (`SC201` static ELF heuristic), missing `DT_NEEDED` native libraries (`SC202`), and cross-library strong global symbol collisions (`SC203`).
- Validate input path arrays, ABI filters, and `--allow-needed` basenames strictly, redact host user paths to `<USER_HOME>`, enforce zero code execution / zero input mutations, and degrade gracefully to `exit_code: 2` / `status: "unable"` if `ANDROID_SDK_TOOLKIT_ROOT` is unset or older than `v0.18.0` without affecting existing tools.
- Report `0.6.0-preview.1` in MCP server initialization metadata.

## v0.5.0-preview.1 - 2026-12-16

- Add the read-only `attribute_16kb_ghost_deps` MCP tool (and matching CLI helper `scripts/attribute_16kb_ghost_deps.py`), delegating to `android-sdk-toolkit` `v0.17.0+` `ghost-16k` to inspect an APK/AAB (or `check_apk.py` JSON report) for unaligned 4 KB 64-bit `.so` files, attribute owners in read-only local Gradle caches/AAR directories, reconstruct full transitive dependency chains (`./gradlew :app:dependencies` / `gradle.lockfile`), correlate root declarations to exact project `file:line` hits, and surface Local Cache Upgrade Radar recommendations (`upgrade_verified_in_local_cache` vs `check_vendor_release_or_exclude`) alongside `summary_markdown`.
- Degrade gracefully to the three-state `exit_code: 2` / `status: "unable"` contract if `ANDROID_SDK_TOOLKIT_ROOT` is unset or points to an older Toolkit checkout, keeping all existing tools (`inspect_apk_16kb`, `inspect_android_project_16kb`, `plan_android_16kb_remediation`, `distill_gradle_failure`) unchanged.
- Report `0.5.0-preview.1` in MCP server initialization metadata.

## v0.4.0-preview.1 - 2026-12-15

- Add the read-only `distill_gradle_failure` MCP tool (and matching CLI helper `scripts/distill_gradle_failure.py`), delegating to `android-sdk-toolkit` `v0.16.0+` `gradle-lens` to compress noisy Gradle, NDK/CMake/Clang, Kotlin/KSP, and `adb logcat` failure logs into a ~25-line structured brief with optional read-only `project_root` `file:line` correlation, SHA-256 loop-breaker error fingerprinting, and built-in host-path redaction.
- Degrade gracefully to the three-state `exit_code: 2` / `status: "unable"` contract if `ANDROID_SDK_TOOLKIT_ROOT` is unset or points to an older Toolkit checkout, keeping all existing pinned-Toolkit tools (`inspect_apk_16kb`, `inspect_android_project_16kb`, `plan_android_16kb_remediation`) unchanged.
- Add `SECURITY.md` documenting supported versions, read-only/offline scope boundaries, and private vulnerability reporting, linked from both `README.md` and `README.zh-CN.md`.
- Report `0.4.0-preview.1` in MCP server initialization metadata.

## v0.3.0 - 2026-12-07

- Add the read-only `plan_android_16kb_remediation` MCP tool. Return the complete Toolkit PageGuard report, scanner exit code and review-only patch text while preserving existing tool contracts. Require an explicitly configured compatible Toolkit; remove temporary outputs after each call.
- Add bilingual planner setup and evidence limits, plus real MCP stdio regression tests for all four report states, dependency evidence, patch parity and missing or older Toolkit errors. Static APK/AAB checks do not imply installation or device acceptance.
- Pin CI and current setup guidance to Toolkit `cd100c634b4e97950cb9b5da4c5e196d8cd54ce8`, the tested v0.14.0 release containing PageGuard. Keep earlier released archives and preview manifests unchanged.
- Report `0.3.0` in MCP initialization metadata instead of an empty server version.

## [v0.2.0](https://github.com/LeeJUNhao791/android-mcp-inspector/releases/tag/v0.2.0) - 2026-12-01

- Add the read-only `inspect_android_project_16kb` MCP tool with complete Toolkit CLI report/exit-code parity, optional ABI requirements and explicitly selected C/C++ source advisories. No build, download, patch or input edit is performed. [#9](https://github.com/LeeJUNhao791/android-mcp-inspector/pull/9)
- Add a paired PageGuard source-preview ZIP builder, exact MCP 2.3.0 runtime dependency pins, bilingual portable setup and synthetic project examples. The preview preserves the existing scanner and MCP contracts; no device acceptance is implied. [#10](https://github.com/LeeJUNhao791/android-mcp-inspector/pull/10)
- Add the 15-second Windows CLI/official Python MCP SDK GIF and document existing-project read-only trials. The GIF uses synthetic inputs; real-project AARs have `elf64_count: 0`, so their pass is not native 16 KB compatibility proof. [#11](https://github.com/LeeJUNhao791/android-mcp-inspector/pull/11)
- Align the paired Toolkit source reference and portable candidate instructions; record four actual desktop project calls on the previously installed snapshot separately from candidate-source verification. [#12](https://github.com/LeeJUNhao791/android-mcp-inspector/pull/12)
- Show actual output from an official Python MCP client inspecting a real MediaPipe debug APK, with reproduction details. The output covers static alignment checks, not device behavior.
- Add contribution guidance and a pull request template distinguishing CLI, MCP, and device evidence. [#7](https://github.com/LeeJUNhao791/android-mcp-inspector/pull/7)

## [v0.1.2](https://github.com/LeeJUNhao791/android-mcp-inspector/releases/tag/v0.1.2) - 2026-11-24

- Add English and Chinese guides for building the pinned MediaPipe Image Classification sample and inspecting its debug APK.
- Include `examples/verify_mediapipe.py` in the source archive to compare the bundled CLI exit code and complete JSON report with `inspect_apk_16kb` over local MCP stdio.
- Record matching reports, passing alignment checks, and Gradle provenance for the tested APK. These checks cover static APK alignment and native library provenance.

## Earlier releases

- [v0.1.1](https://github.com/LeeJUNhao791/android-mcp-inspector/releases/tag/v0.1.1)
- [v0.1.0](https://github.com/LeeJUNhao791/android-mcp-inspector/releases/tag/v0.1.0)
