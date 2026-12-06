# PageGuard remediation planner

[English](pageguard-planner.md) · [简体中文](pageguard-planner.zh-CN.md)

The additive read-only MCP tool `plan_android_16kb_remediation` delegates to the configured trusted Toolkit checkout. Existing inspection tools keep their inputs and output contracts. The v0.3.0 source candidate and CI pin tested [Toolkit `e8db80be81c7329c2228928a4d52c0df6da9a51e`](https://github.com/LeeJUNhao791/android-sdk-toolkit/commit/e8db80be81c7329c2228928a4d52c0df6da9a51e), containing `skills/apk-page-size-check/scripts/pageguard.py`; older checkouts without the planner return a setup tool error.

Start this server with `ANDROID_SDK_TOOLKIT_ROOT` pointing to that Toolkit, using the existing pinned MCP runtime setup. No new runtime dependencies are introduced. The planner starts no builds, downloads, device commands, or remote issue creation.

## Input

```json
{
  "artifact_path": "/work/app.apk",
  "aars": ["/work/sdk.aar"],
  "aar_manifest": "/work/resolved-aars.json",
  "source_map": "/work/source-map.json"
}
```

Only `artifact_path` is required. Use local absolute paths for unambiguous client calls. APK and AAB inputs are accepted; at most 100 candidate AARs. The [Toolkit contract](https://github.com/LeeJUNhao791/android-sdk-toolkit/blob/main/docs/pageguard.md) defines dependency and source-map formats. Supply only inputs you own or are authorized to inspect.

## Output and limits

The result contains `exit_code`, the complete Toolkit `report`, and `patch_previews` (a list of `{path, diff}`). Reports are generated in a private temporary directory, patch contents are read, and that directory is removed before the tool returns. No permanent output directory or input modification is created by this tool. To retain an output bundle, run the Toolkit CLI separately with a fresh output directory.

`pass=0`, `fail=1`, `invalid=2`, `not_applicable=3` are ordinary inspection results, not MCP tool errors. Missing/incompatible Toolkit, unreadable generated patches, or a 120-second planner timeout produce a tool error. A maximum of 100 patch previews of 256 KiB each is returned. Reports and patches may include local details; review them before sharing or applying.

Native-byte SHA matches identify candidates within the supplied AAR scope. Multiple candidates remain ambiguous; Maven coordinates require supplied dependency evidence. Source associations are declared local evidence, not authenticated compiler provenance. AAB static results do not prove final APK ZIP alignment, installation, JNI behavior, or a 16 KB device run. Patches are proposals: apply only in a project copy, rebuild, and rescan.

## Local verification

With the compatible Toolkit selected and the pinned MCP dependencies installed:

```sh
python -B -m unittest discover -s tests -p test_pageguard_stdio.py -v
```

Tests use explicitly synthetic inspection-only APK/AAR envelopes, not installable apps. They exercise real SDK stdio calls, all four statuses, dependency evidence, patch text, unchanged inputs and older Toolkit errors. Separate fresh JNI builds and public AAR scans are recorded as release evidence, not device acceptance.
