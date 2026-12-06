# Reproduce the real Gradle case

This is a **controlled real Gradle case**: the added CMake harness intentionally overrides NDK r28 to 4 KB to exercise repair. It is not an untouched public-app defect. WebRTC 150 is healthy here and is not repaired.

This source-only helper reuses `android-delivery-workflows/examples/android-app` and adds the pinned public Android hello-jni sample. It builds actual debug APK/AAB outputs. There are no bundled APK/AAB/AAR/SO/JAR files, keys, or build products in this helper directory.

Tested checkout: android-delivery-workflows `9d22eb6f8911b0f0fdc627086c5de40c3e63c0dd`. Tested environment: Python 3.11, JDK 17.0.12, Gradle 8.13, AGP 8.13.1, Kotlin 2.2.10, Android SDK 35, NDK 28.2.13676358, CMake 3.22.1. The new JNI target is arm64-v8a only. The existing app and WebRTC `io.github.webrtc-sdk:android:150.7871.01` dependency are retained. Normal AGP symbol stripping stays enabled.

The helpers are documentation support under this repository's MIT license. They are not new server tools. Upstream Android source is downloaded unchanged with its Apache-2.0 license; no upstream native bytes are bundled.

## Set up and build

Continue from the parent directory in the [five-minute guide](../five-minute-guide.md), with `$pageguardPython` set. Use short new case/evidence paths outside the checkouts. Set `JAVA_HOME` to JDK 17 and replace `$Sdk` with your SDK location. Do not point `$Case` or `$Patched` at a user project. The helper copies a trusted clean pinned workflow checkout; verify `git status --porcelain` prints nothing.

```powershell
git clone https://github.com/LeeJUNhao791/android-delivery-workflows.git
git -C android-delivery-workflows checkout 9d22eb6f8911b0f0fdc627086c5de40c3e63c0dd
git -C android-delivery-workflows status --porcelain
$Workflow = (Resolve-Path 'android-delivery-workflows').Path
$Inspector = (Resolve-Path 'android-mcp-inspector').Path
$Toolkit = (Resolve-Path 'android-sdk-toolkit').Path
$Sdk = 'C:/Android/Sdk'
$env:JAVA_HOME = 'C:/Java/jdk-17'
& "$env:JAVA_HOME/bin/java.exe" -version
$Case = 'C:/pg-before'
$Patched = 'C:/pg-after'
$Evidence = 'C:/pg-evidence'
New-Item -ItemType Directory -Path $Evidence
```

`setup-gradle-case.py` requires Python 3.10+ and downloads three source files from Android ndk-samples commit `485f2b9d19fddee10d67010a8f89a9c66d8e2734`; each SHA-256 is pinned. Preserve the downloaded Apache license. The copied workflow sources retain their MIT license.

```powershell
& $pageguardPython -B "$Inspector/docs/examples/setup-gradle-case.py" --workflow-repo $Workflow --destination $Case --android-sdk $Sdk
Push-Location -LiteralPath $Case
.\gradlew.bat --no-daemon --stacktrace --console=plain clean :app:assembleDebug :app:bundleDebug :app:exportDebugAarManifest
Pop-Location
```

The recorded acceptance used `--offline` because all dependencies were cached. Omit it for a fresh environment. Each real build took 82.59 s before and 44.20 s after in that environment; these are one-run observations, not performance guarantees.

The outputs are `app/build/outputs/apk/debug/app-debug.apk`, `app/build/outputs/bundle/debug/app-debug.aab`, and `app/build/reports/apk-16kb/resolved-aars.json`. That manifest comes from the same Gradle invocation and names the actual resolved WebRTC AAR.

## Review the preview, apply in a copy, rebuild

Choose `$Evidence` outside `$Case`, with existing parents and new file/output paths. Build a map for each format because the AAB entry has a `base/` prefix:

```powershell
& $pageguardPython -B "$Inspector/docs/examples/make-source-map.py" --project $Case --artifact "$Case/app/build/outputs/apk/debug/app-debug.apk" --output "$Evidence/apk-source-map.json"
& $pageguardPython -I -B "$Toolkit/skills/apk-page-size-check/scripts/pageguard.py" "$Case/app/build/outputs/apk/debug/app-debug.apk" --aar-manifest "$Case/app/build/reports/apk-16kb/resolved-aars.json" --source-map "$Evidence/apk-source-map.json" --output-dir "$Evidence/before-apk"
& $pageguardPython -B "$Inspector/docs/examples/make-source-map.py" --project $Case --artifact "$Case/app/build/outputs/bundle/debug/app-debug.aab" --output "$Evidence/aab-source-map.json"
& $pageguardPython -I -B "$Toolkit/skills/apk-page-size-check/scripts/pageguard.py" "$Case/app/build/outputs/bundle/debug/app-debug.aab" --aar-manifest "$Case/app/build/reports/apk-16kb/resolved-aars.json" --source-map "$Evidence/aab-source-map.json" --output-dir "$Evidence/before-aab"
```

Expected before: exit 1/fail, one `rebuild_owned_source` patch, and WebRTC direct-byte origin `maven`. Without the resolved manifest, a supplied exact AAR candidate is `single_candidate` with source kind `unknown`.

Preserve before outputs. The helper can create a second identical source-only case in the new `$Patched` directory, avoiding a copy of build caches. Review the diff, then apply it only there. On Windows use `core.autocrlf=false`, then verify the CMake SHA against `expected_after_sha256` before building:

```powershell
& $pageguardPython -B "$Inspector/docs/examples/setup-gradle-case.py" --workflow-repo $Workflow --destination $Patched --android-sdk $Sdk
Get-Content -LiteralPath "$Evidence/before-apk/cmake-001.patch"
git -c core.autocrlf=false -C $Patched apply --check "$Evidence/before-apk/cmake-001.patch"
git -c core.autocrlf=false -C $Patched apply "$Evidence/before-apk/cmake-001.patch"
$preview = Get-Content -LiteralPath "$Evidence/before-apk/report.json" -Raw | ConvertFrom-Json
$actual = (Get-FileHash -LiteralPath "$Patched/app/src/main/cpp/CMakeLists.txt" -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $preview.patches[0].expected_after_sha256) { throw 'CMake hash mismatch; stop before build' }
Push-Location -LiteralPath $Patched
.\gradlew.bat --no-daemon --stacktrace --console=plain clean :app:assembleDebug :app:bundleDebug :app:exportDebugAarManifest
Pop-Location
```

Regenerate maps from `$Patched` actual outputs into new paths and rescan both formats. Expected after: exit 0/pass, zero patch previews. Do not reuse the old map or resolved manifest with a different project build.

```powershell
& $pageguardPython -B "$Inspector/docs/examples/make-source-map.py" --project $Patched --artifact "$Patched/app/build/outputs/apk/debug/app-debug.apk" --output "$Evidence/after-apk-source-map.json"
& $pageguardPython -I -B "$Toolkit/skills/apk-page-size-check/scripts/pageguard.py" "$Patched/app/build/outputs/apk/debug/app-debug.apk" --aar-manifest "$Patched/app/build/reports/apk-16kb/resolved-aars.json" --source-map "$Evidence/after-apk-source-map.json" --output-dir "$Evidence/after-apk"
& $pageguardPython -B "$Inspector/docs/examples/make-source-map.py" --project $Patched --artifact "$Patched/app/build/outputs/bundle/debug/app-debug.aab" --output "$Evidence/after-aab-source-map.json"
& $pageguardPython -I -B "$Toolkit/skills/apk-page-size-check/scripts/pageguard.py" "$Patched/app/build/outputs/bundle/debug/app-debug.aab" --aar-manifest "$Patched/app/build/reports/apk-16kb/resolved-aars.json" --source-map "$Evidence/after-aab-source-map.json" --output-dir "$Evidence/after-aab"
```

## Evidence limits

The supported CMake file deliberately has exactly four recognized commands; this does not demonstrate automatic repair of arbitrary CMake projects. The source map is a user declaration checked against actual local bytes, not authenticated compiler provenance or authorship. With normal stripping, mapping the prestrip `app/build/intermediates/cxx/.../obj/.../libhello-jni.so` produced `needs_evidence` and no patch. Mapping the actual `stripped_native_libs` output matched the packaged bytes and allowed the narrow preview.

APK ELF and ZIP alignment were checked. AAB ELF inspection alone does not check generated APK ZIP alignment. The recorded extra check used cached bundletool 1.18.1 to validate the after AAB and generate a universal APK with a standard debug key; that generated APK also passed static ELF/ZIP checks. No device installation, 16KB runtime, RELRO acceptance, store acceptance, remote issue, or production signing is claimed.

## Public source origins

- Workflow base: [android-delivery-workflows at the tested revision](https://github.com/LeeJUNhao791/android-delivery-workflows/tree/9d22eb6f8911b0f0fdc627086c5de40c3e63c0dd/examples/android-app), MIT; copied `LICENSE-workflow` is retained.
- Android NDK sample: [ndk-samples 485f2b9](https://github.com/android/ndk-samples/tree/485f2b9d19fddee10d67010a8f89a9c66d8e2734/hello-jni), Apache-2.0. The helper pins SHA-256 of `hello-jni.c`, `HelloJni.java` and the upstream `LICENSE`; a mismatch stops setup.
- Maven dependency: `io.github.webrtc-sdk:android:150.7871.01`, resolved by the original Gradle project. No AAR/APK/AAB, credentials, debug key or build products are distributed here.

For the recognized four-line CMake file, before SHA-256 is `c0c814e79ed77df682f7189ee607e8ab3c6b14ac162234347412d356dae03c06`; expected after is `a8566f4e76359826ee2e5d0fda0f783e041c25872add204e061c02ebfcd6f320`. Preserve UTF-8/LF. A previous ordinary Windows `git apply` inherited `core.autocrlf` and changed LF to CRLF; the after-hash check rejected that attempt. The explicit `-c core.autocrlf=false` commands above passed.
