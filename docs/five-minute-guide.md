# Five minutes to your first PageGuard report

[简体中文](five-minute-guide.zh-CN.md) · [15-second Gradle replay](assets/gradle-demo.gif) · [Feedback template](feedback-template.md)

Start with a static report on an existing authorized APK/AAB, or the clearly labelled synthetic fixture below. Five minutes is a first-report target **after Python/dependencies and source are available**. Cold downloads of Android SDK/Gradle/NDK and full app builds are outside that target.

## 1. Prepare pinned source

Use a new short parent directory, for example `C:/pg-src`. Windows deep paths can fail before commands run. This guide was rehearsed on Windows; the [portable guide](portable-preview.md) documents Linux setup without claiming Linux acceptance.

```powershell
git clone https://github.com/LeeJUNhao791/android-mcp-inspector.git
git -C android-mcp-inspector checkout 875aacea2139015eadfba9ce68a030f95ab114d2
git clone https://github.com/LeeJUNhao791/android-sdk-toolkit.git
git -C android-sdk-toolkit checkout e9a2160549118ca0dce0cfd437ba297e45db6911
python -m venv pageguard-env
$pageguardPython = (Resolve-Path 'pageguard-env/Scripts/python.exe').Path
& $pageguardPython -m pip install -r android-mcp-inspector/requirements-portable.txt
& $pageguardPython -m pip check
$env:ANDROID_SDK_TOOLKIT_ROOT = (Resolve-Path 'android-sdk-toolkit').Path
```

The Inspector pin is the **documentation helper commit**. Its server/checker bytes are unchanged from the recorded runtime baseline `488e19aab4583728b8b6b48b5913b523f0aa9b60`; Toolkit was recorded at the pin above. This guide and replay were added after that helper commit. Existing released preview ZIPs were not replaced and do not contain this new example.

The declared setup was checked with Python 3.11.4 and MCP 2.3.0. A fresh external venv and pinned dependency installation passed using the host cache/network; this is not a clean-machine or fully offline installation claim. An already approved environment matching the pins can replace `pageguard-env`. No Android SDK is needed for static inspection.

## 2. Make the first report

From the parent directory used above, create inspection-only synthetic projects outside the checkouts:

```powershell
& $pageguardPython -B android-mcp-inspector/examples/make_project_trial.py 'synthetic-projects'
& $pageguardPython -I -B android-sdk-toolkit/skills/android-project-check/scripts/check_project.py 'synthetic-projects/pass' --source-file pages.cpp --output-dir 'synthetic-pass-report'
```

Expected: exit **0**, `report.json` and bilingual `report.md`. The report has `status: "pass"`, one synthetic ELF64 library and one `page_size_definition` advisory at `pages.cpp:2`. An advisory does not change AAR status. These are **synthetic inspection fixtures**, not Gradle apps or device evidence. On retry, use new fixture and output directories; existing data is preserved.

For an actual APK/AAB you own or are authorized to inspect, select absolute input and new output paths with an existing output parent:

```powershell
& $pageguardPython -I -B android-sdk-toolkit/skills/apk-page-size-check/scripts/pageguard.py 'C:/build/app.apk' --output-dir 'C:/reports/new-app-preview'
```

Exit/report pairs are `0/pass`, `1/fail`, `2/invalid`, `3/not_applicable`. A negative inspection is a business result. Inspect `libraries`, `origin` and `remediation`; without candidate AAR/dependency/source evidence, attribution can remain unknown and no source patch is justified. APK ELF and ZIP checks, AAB ELF checks and device behavior are separate.

## 3. Use the same planner through MCP

Configure your existing local stdio client with actual absolute paths:

```json
{
  "mcpServers": {
    "pageguard": {
      "command": "C:/pg-src/pageguard-env/Scripts/python.exe",
      "args": ["-B", "C:/pg-src/android-mcp-inspector/server.py"],
      "env": {"ANDROID_SDK_TOOLKIT_ROOT":"C:/pg-src/android-sdk-toolkit"}
    }
  }
}
```

Call `plan_android_16kb_remediation` with the artifact and, when available, evidence from the same build:

```json
{
  "artifact_path":"C:/build/app.apk",
  "aar_manifest":"C:/build/resolved-aars.json",
  "source_map":"C:/build/source-map.json"
}
```

Only `artifact_path` is required. The tool returns `exit_code`, the complete `report` and `patch_previews`; it never applies patches or runs Gradle. For patch input/output rules see the [planner contract](pageguard-planner.md). To retain reports and patch files, use the CLI with a new output directory.

## 4. Reproduce the controlled real Gradle loop (optional)

Follow the [source-only Gradle example](examples/README.md) for pinned clone/setup, actual APK/AAB build, same-build resolved AAR export, exact stripped-output map, reviewed patch in a copy, hash check, rebuild and rescan.

This is a **controlled real Gradle project** assembled from public sources. Its narrow CMake harness deliberately adds an explicit **4 KB linker override under NDK r28** to exercise repair. It is not a defect discovered in an untouched public app. WebRTC `150.7871.01` already passes in this case and is not repaired. All APK/AAB carriers here came from Gradle, not synthetic ZIP construction.

The documented helper refuses existing destinations and destinations inside the source checkouts. Use the current documentation helper from the Inspector pin in step 1. Prerequisites for this separate example: JDK 17, SDK 35, Gradle 8.13, AGP 8.13.1, NDK 28.2.13676358 and CMake 3.22.1. The example retains MIT workflow licensing and downloads pinned Apache-2.0 NDK sample sources with SHA-256 checks. It distributes no native binaries or keys.

## What the actual run established

| Stage | Observed result on 2026-12-06 |
| --- | --- |
| Baseline real debug APK and AAB | `fail`, exit 1; `hello-jni` ELF 4 KB; one narrow `rebuild_owned_source` preview |
| Healthy WebRTC library | Actual AAR/native byte match; `single_candidate`, source kind `maven` with same-build resolved manifest |
| Normal stripping countercase | Prestrip bytes differ from packaged bytes: `needs_evidence`, no patch |
| Reviewed copy-only patch → clean Gradle rebuild | APK/AAB `pass`, exit 0; zero new patches |
| Official MCP SDK 2.3.0 | All four complete CLI reports and patch previews match; inputs unchanged |
| Separate bundletool 1.18.1 step | After AAB validates; generated universal APK passes static ELF/ZIP checks using debug signing |

Normal AGP symbol stripping stayed enabled. The map uses the matching `stripped_native_libs` output, not the larger CMake prestrip output. This is declared local evidence with hash checks; compiler provenance and ownership remain unauthenticated. Independent build artifact hashes may differ due to signatures, timestamps and absolute debug paths.

On Windows, apply only the reviewed patch to a new copy with `git -c core.autocrlf=false apply --check` and `apply`. Preserve UTF-8/LF and verify the CMake hash against `expected_after_sha256` before building. The recorded after hash is `a8566f4e76359826ee2e5d0fda0f783e041c25872add204e061c02ebfcd6f320`. A prior ordinary `git apply` inherited CRLF conversion; the hash check caught it. Use fresh source maps, resolved manifests and output directories after rebuilding.

The [15-second demo](assets/gradle-demo.gif) is an **edited transcript rendering, not a live screen recording or task runtime**. Actual cached builds took 82.59 s before and 44.20 s after; these are single observations. [Transcript and provenance](assets/gradle-demo.provenance.json) identify sources, inputs, outputs and limits. This narrow CMake case does not establish arbitrary-project repair, installation, JNI/device behavior, 16 KB runtime, RELRO, store acceptance or production signing.

[Send a sanitized first-use report](feedback-template.md) with the command, source revisions, input origin/hash, exit/status and first confusing step.
