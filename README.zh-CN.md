# Android MCP Inspector

配套 Toolkit 的源码 ZIP、固定 MCP 依赖和无需 Android SDK 的准备方法见
[PageGuard 便携源码预览包](docs/portable-preview.zh-CN.md)。该本地预览与正式发布分开。

[![CI](https://github.com/LeeJUNhao791/android-mcp-inspector/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/LeeJUNhao791/android-mcp-inspector/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/LeeJUNhao791/android-mcp-inspector)](https://github.com/LeeJUNhao791/android-mcp-inspector/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[English](README.md)

本地 MCP 服务，通过 stdio 提供 `inspect_apk_16kb` 工具，检查 APK 的 ELF 段与 ZIP 布局是否满足 Android 16 KB 对齐要求。可结合同一次构建的 AAR 清单和原生库溯源数据，查找候选依赖。

当前版本为 **v0.7.0**（新增只读工具 `check_kmp_16kb` 对接 `android-sdk-toolkit` `v0.19.0+`，并保留 `check_so_clash` 对接 `v0.18.0+`、`attribute_16kb_ghost_deps` 对接 `v0.17.0+`、`distill_gradle_failure` 对接 `v0.16.0+` 及 **v0.3.0** 固定 [Toolkit `cd100c634b4e97950cb9b5da4c5e196d8cd54ce8`](https://github.com/LeeJUNhao791/android-sdk-toolkit/commit/cd100c634b4e97950cb9b5da4c5e196d8cd54ce8) 的兼容）。变更见 [CHANGELOG.md](CHANGELOG.md) · 安全策略见 [SECURITY.md](SECURITY.md)。

工具读取你拥有或获准检查的本地文件，不修改 APK 或修复 ELF。静态检查结果不等于真机安装、启动或运行验证。

## MCP 工具一览

全部 7 个 stdio MCP 工具均严格**只读**（`readOnlyHint: true`、`openWorldHint: false`）、100% 离线运行，绝不执行 Gradle/CMake，也不修改任何输入文件：

| MCP 工具 | CLI 辅助入口 / Skill | 最低 Toolkit 版本 | 能力范围与退出码 |
| --- | --- | --- | --- |
| `inspect_apk_16kb` | 内置 `vendor/apk-page-size-check` | 内置（无需外部） | APK 16 KB ELF64 与 ZIP 对齐检查 + AAR/strip 链溯源（`0` pass、`1` fail、`2` invalid、`3` not_applicable） |
| `inspect_android_project_16kb` | `android-project-check` | `v0.14.0+` | 本地 Android/UTS 工程 AAR 16 KB 巡检 + C/C++ 源码提示（`0`/`1`/`2`/`3` no_matches） |
| `plan_android_16kb_remediation` | `pageguard` | `v0.14.0+` | 基于显式证据的 APK/AAB 归因与审阅用 CMake 补丁预览（`0`/`1`/`2`/`3`） |
| `distill_gradle_failure` | `scripts/distill_gradle_failure.py`（`gradle-lens`） | `v0.16.0+` | 压缩 Gradle/NDK/KSP/logcat 噪音日志为 ~25 行根因简报与 SHA-256 防死循环指纹（`0` clean、`1` failed、`2` unable） |
| `attribute_16kb_ghost_deps` | `scripts/attribute_16kb_ghost_deps.py`（`ghost-16k`） | `v0.17.0+` | 4 KB `.so` 幽灵依赖 Maven 归因、`file:line` 定位与本地缓存 16 KB 升级雷达（`0` aligned、`1` unaligned、`2` unable） |
| `check_so_clash` | `scripts/check_so_clash.py`（`so-clash`） | `v0.18.0+` | `.so` ABI 漂移（`SC101`）、安全 `pickFirsts`（`SC102`）、STL 混用（`SC201`）、缺失 `DT_NEEDED`（`SC202`）、强符号冲突（`SC203`）（`0` clean、`1` clash、`2` unable） |
| `check_kmp_16kb` | `scripts/check_kmp_16kb.py`（`kmp-16k`） | `v0.19.0+` | AGP 9.0 + KMP 插件/版本门禁、cinterop/CMake 16 KB 链接参数、ELF64 `PT_LOAD`、`.aab` ZIP 与纯标准库 protobuf `BundleConfig.pb` 解析（`KM101`–`KM303`，支持 `fail_on`）（`0` clean、`1` blocked、`2` unable） |

## 从受控真实 Gradle 流程开始

[五分钟源码上手](docs/five-minute-guide.zh-CN.md) · [首次使用反馈](docs/feedback-template.md)

![剪辑转录渲染：受控 Gradle APK/AAB 构建、补丁审阅、副本重建与静态复扫](docs/assets/gradle-demo.gif)

使用公开源码组装受控 Gradle 样例，刻意加入 4 KB linker override 验证修复闭环；WebRTC 150 本来合规。APK/AAB 由 Gradle 实际生成。15 秒是剪辑转录动画长度，不是现场录屏；缓存构建用时 82.59 秒 / 44.20 秒。[固定源码、复现方法与边界](docs/five-minute-guide.zh-CN.md#本次真实运行证明了什么)。

## PageGuard：15 秒项目检查演示

![Windows 实际录屏：CLI 与官方 Python MCP SDK 检查同一组合成 AAR 和 C++ 样例](docs/assets/pageguard-demo.gif)

CLI 和通过 stdio 调用的官方 Python MCP SDK 返回相同的完整报告：合成 ELF 的 `p_align=4096`，明确的 C++ 页大小定义产生一条建议。这是实际工具录屏，不是 Codex 界面录屏，也不是可安装应用的测试。

**从这里开始：**[Windows 双仓库源码 ZIP 上手](docs/portable-preview.zh-CN.md)。已在 Windows 完成干净解压及缓存依赖安装验收；Linux 全新安装尚未独立验收。静态 AAR/源码检查不证明最终 APK ZIP 对齐、安装、JNI 或 16 KB 设备行为，也不应用补丁。[录屏来源与 SHA-256](docs/assets/media-manifest.json)。

![真实 MCP stdio 调用：MediaPipe APK 静态检查通过，完整报告与 CLI 一致](docs/assets/inspector-demo.png)

2026-11-26 用官方 Python MCP 客户端实际调用本地服务，将输出制作成静态可视化。真实 MediaPipe 调试 APK 的静态对齐检查通过，设备运行需单独验证。[复现调用与输入哈希](docs/assets/demo.md)。

## 安装与自检

使用 Python 3.11 或更新版本。在仓库根目录执行，把虚拟环境放在仓库外。

Windows PowerShell：

```powershell
$inspectorEnv = Join-Path $env:TEMP 'android-mcp-inspector-venv'
python -m venv $inspectorEnv
$inspectorPython = Join-Path $inspectorEnv 'Scripts/python.exe'
& $inspectorPython -m pip install -r requirements.txt
# 项目和规划工具测试还需下文固定版本的 Toolkit 检出目录。
$env:ANDROID_SDK_TOOLKIT_ROOT = 'C:/path/to/android-sdk-toolkit'
& $inspectorPython -B -m unittest discover -s tests -v
```

Ubuntu：

```bash
python3 -m venv ~/.venvs/android-mcp-inspector
~/.venvs/android-mcp-inspector/bin/python -m pip install -r requirements.txt
# 项目和规划工具测试还需下文固定版本的 Toolkit 检出目录。
export ANDROID_SDK_TOOLKIT_ROOT=/path/to/android-sdk-toolkit
~/.venvs/android-mcp-inspector/bin/python -B -m unittest discover -s tests -v
```

依赖固定在 [requirements.txt](requirements.txt)。测试使用官方 Python MCP 客户端，通过真实 stdio 启动服务，并与检查器直接运行的完整输出比较；输入使用合成样例。

## 接入 MCP 客户端

将虚拟环境中的 Python 可执行文件设为启动命令，`server.py` 设为唯一参数。

### VS Code 编辑器管理的 MCP

在 VS Code 打开仓库目录，创建 `.vscode/mcp.json`。把 `command` 替换为虚拟环境 Python 的绝对路径。

```json
{
  "servers": {
    "android-mcp-inspector": {
      "type": "stdio",
      "command": "C:/path/to/android-mcp-inspector-venv/Scripts/python.exe",
      "args": ["${workspaceFolder}/server.py"]
    }
  }
}
```

在命令面板运行 **MCP: List Servers**，启动 `android-mcp-inspector`。编辑器配置与 Copilot 转发方式见 [Microsoft 配置参考](https://code.visualstudio.com/docs/agents/reference/mcp-configuration#editor-managed-configuration-for-local-harness-compatibility)。

### 使用 `mcpServers` 的客户端

Python 和 `server.py` 均填写绝对路径。

```json
{
  "mcpServers": {
    "android-mcp-inspector": {
      "command": "C:/path/to/android-mcp-inspector-venv/Scripts/python.exe",
      "args": ["C:/path/to/android-mcp-inspector/server.py"]
    }
  }
}
```

## 试用合成 APK

从 `v0.1.1` 起，发布的源码包包含此示例。从源码根目录生成样例，输出目录必须尚不存在：

```powershell
python -B examples/make_trial.py 'C:/Temp/Android MCP Trial'
```

生成器仅使用 Python 标准库和仓库内测试夹具，可离线运行。生成 `trial.apk`、`device.aar`、`decoy.aar` 和 `aar-manifest.json`。这些合成归档仅供检查，不用于安装运行。

在客户端调用 `inspect_apk_16kb`，传入以下参数；若修改了生成目录，同时修改两个路径：

```json
{
  "apk_path": "C:/Temp/Android MCP Trial/trial.apk",
  "aar_manifest": "C:/Temp/Android MCP Trial/aar-manifest.json"
}
```

这个样例故意不满足 ELF 对齐要求，成功复现时应返回失败报告：

| 字段 | 预期值 |
| --- | --- |
| `exit_code`、`report.status`、`report.page_size` | `1`、`fail`、`16384` |
| `report.libraries[0].entry` | `lib/arm64-v8a/libdevice.so` |
| 同一库的 `elf`、`zip`、`zip_data_offset` | `fail`、`pass`、`16384` |
| `load_issues[0].p_align` | `4096` |
| `origin.status`、`origin.candidates[0].coordinate` | `single_candidate`、`example:device-native:1` |
| `origin.sha256` | `7240b15ae351fa6c080791c11a763db475d3286c134d956ac6b8cf38adac5b88` |

两个 AAR 都含有 `jni/arm64-v8a/libdevice.so`，只有 `device.aar` 的库字节与 APK 中相同。

## 验证真实 MediaPipe APK

构建 Google 的 Image Classification 示例，用 Inspector 正式版的 CLI 和 MCP 服务检查 debug APK。见 [MediaPipe 验证指南](examples/mediapipe.zh-CN.md)。

## 检查自己的 APK

路径指向运行服务的机器。可选的 `aar_manifest` 和 `native_provenance` 必须来自 APK 的同一次构建；提供 `native_provenance` 时必须同时提供 `aar_manifest`。

```json
{
  "apk_path": "C:/Android builds/app-debug.apk",
  "aar_manifest": "C:/Android builds/resolved aars.json",
  "native_provenance": "C:/Android builds/native provenance.json"
}
```

结构化响应包含 `exit_code` 和完整的 `report`。以下四种检查结果都会作为工具结果返回；其中 `fail` 表示检查完成后发现不对齐。

| 退出码 | 报告状态 | 含义 |
| --- | --- | --- |
| `0` | `pass` | 已检查的库满足适用的对齐检查。 |
| `1` | `fail` | 至少一个已检查库未通过 ELF 或 ZIP 对齐检查。 |
| `2` | `invalid` | APK 或附带输入被检查器拒绝。 |
| `3` | `not_applicable` | 没有 arm64-v8a 或 x86_64 共享库，且所有适用的 ZIP 对齐检查通过。 |

溯源结果保留 `single_candidate`、`multiple_candidates` 或 `unknown`。候选 AAR 及证据方法以报告为准；同名库不代表已经确认来源。

## 反馈与上游

首次使用合成样例的体验请回复 [Issue #3](https://github.com/LeeJUNhao791/android-mcp-inspector/issues/3)。可复现的缺陷请使用 [Bug 模板](https://github.com/LeeJUNhao791/android-mcp-inspector/issues/new?template=bug_report.md)，删除私有路径并使用可公开的样例。

内置检查器和 CLI 测试来自 [Android SDK Toolkit v0.8.0](https://github.com/LeeJUNhao791/android-sdk-toolkit/tree/dbd640e7b4ccd8a87beb8ca1ed21be3b301b979c/skills/apk-page-size-check)，适用本仓库的 [MIT 许可证](LICENSE)。可独立运行内置 CLI 测试：

```sh
python -B -m unittest discover -s vendor/apk-page-size-check/tests -v
```

## 参与贡献与安全策略

提交问题或改动前，请阅读[贡献指南](CONTRIBUTING.md)中的复现信息、开发检查与拉取请求说明；安全边界与漏洞私密上报请见[安全策略](SECURITY.md)。

## AGP 9.0 + KMP 与 `.aab` `BundleConfig.pb` 16 KB 交付门禁

![15 秒剪辑转录渲染：官方 Python MCP SDK 与 CLI 在合成 KMP 工程和 .aab 上捕获 KM101-KM303 全部规则并解析二进制 BundleConfig.pb，迁移复扫后以 PAGE_ALIGNMENT_16K 全绿通过](docs/assets/kmp-16k-mcp-demo.gif)

以上 15 秒终端转录动画由 `check_kmp_16kb` 的实际离线运行结果渲染而成（官方 Python MCP SDK `mcp==2.3.0` stdio 与 `scripts/check_kmp_16kb.py`，基线 `v0.7.0` + `android-sdk-toolkit` `v0.19.0`），输入均为 `android-sdk-toolkit/skills/kmp-16k/examples/build_fixtures.py` 生成的**合成** AGP 9.0 + KMP 工程目录、`arm64-v8a` ELF64 `.so`、二进制 protobuf `BundleConfig.pb` 与 `.aab` 夹具。MCP stdio 与 CLI 返回完全一致的 JSON 与退出码（修复前 `1` 捕获 `KM101`–`KM303` 全部 8 条规则，修复后 `0` 通过并验证 `PAGE_ALIGNMENT_16K`），自动将宿主路径脱敏为 `<USER_HOME>`、密钥脱敏为 `<REDACTED_SECRET>`，输入文件哈希未变。本动画为合成夹具的转录渲染，不是现场录屏、可安装构建或真机 16 KB 运行证明。[完整转录文本](docs/assets/kmp-16k-mcp-demo-transcript.txt) · [媒体清单与 SHA-256](docs/assets/media-manifest.json)。

自 **v0.7.0** 起，新增只读 MCP 工具 `check_kmp_16kb`（及对应 CLI 辅助入口 `scripts/check_kmp_16kb.py`），委托外部 `android-sdk-toolkit` `v0.19.0+` 的 [`kmp-16k`](https://github.com/LeeJUNhao791/android-sdk-toolkit/blob/main/skills/kmp-16k/SKILL.md) 对 Kotlin Multiplatform + AGP 9.0 工程、`.aab`（含零依赖纯标准库二进制 protobuf `BundleConfig.pb` 解码）、`.aar` 与 `.so` 目录执行纯离线静态检查。

```json
{
  "project_dir": "C:/Android projects/kmp-app",
  "aab_path": "C:/Android builds/app-release.aab",
  "aar_paths": ["C:/Android builds/vendor.aar"],
  "so_dirs": ["C:/Android builds/native-libs"],
  "fail_on": "high"
}
```

`project_dir`、`aab_path`、`aar_paths`、`so_dirs` 至少提供其一（`fail_on` 可选：`"high"`、`"medium"` 或 `"low"`）。返回遵循三态退出约定（`0`=`clean`、`1`=`blocked`、`2`=`unable`），`report` 包含 `versions`、解码后的 `bundle_config`、`elf64_libraries`、`summary`（含 `KM101`–`KM303` 计数）、`findings[]`、`boundaries` 与 `summary_markdown`。未配置 `ANDROID_SDK_TOOLKIT_ROOT` 或版本早于 `v0.19.0` 时，优雅返回 `exit_code: 2` / `status: "unable"`，不影响既有工具。仅纯离线静态分析，不执行 Gradle/CMake/原生代码、无网络访问、宿主路径脱敏为 `<USER_HOME>`、凭据密钥脱敏为 `<REDACTED_SECRET>`、绝不修改输入文件。

```sh
python -I -B scripts/check_kmp_16kb.py /path/to/kmp-project --aab app-release.aab --fail-on=high
```

## 原生 `.so` 冲突、安全 `pickFirsts`、STL 混用与缺失 `DT_NEEDED` 检查

![15 秒剪辑转录渲染：官方 Python MCP SDK 与 CLI 在合成 AAR 夹具上捕获 SC101 libc++_shared.so 漂移与 SC202 缺失 DT_NEEDED，并在对齐复扫后输出 SC102 安全 pickFirsts](docs/assets/so-clash-mcp-demo.gif)

以上 15 秒终端转录动画由 `check_so_clash` 的实际离线运行结果渲染而成（官方 Python MCP SDK `mcp==2.3.0` stdio 与 `scripts/check_so_clash.py`，基线 `v0.6.0-preview.1` + `android-sdk-toolkit` `v0.18.0`），输入均为 `android-sdk-toolkit/skills/so-clash/examples/build_fixtures.py` 生成的**合成** `arm64-v8a` ELF64 AAR 夹具。MCP stdio 与 CLI 返回完全一致的 JSON 与退出码（修复前 `1` 捕获 `SC101` `libc++_shared.so` 漂移与 `SC202` 缺失 `libhelper.so`，修复后 `0` 通过并输出 `SC102` 安全 `pickFirsts`），宿主路径脱敏为 `<USER_HOME>`，输入文件哈希未变。本动画为合成夹具的转录渲染，不是现场录屏、可安装构建或真机动态链接运行证明。[完整转录文本](docs/assets/so-clash-mcp-transcript.txt) · [媒体清单与 SHA-256](docs/assets/media-manifest.json)。

自 **v0.6.0-preview.1** 起，新增只读 MCP 工具 `check_so_clash`（及对应 CLI 辅助入口 `scripts/check_so_clash.py`），委托外部 `android-sdk-toolkit` `v0.18.0+` 的 [`so-clash`](https://github.com/LeeJUNhao791/android-sdk-toolkit/blob/main/skills/so-clash/SKILL.md) 对一个或多个 `.aar`、`.apk`、`.aab` 或原生库目录执行纯标准库 ELF64/ELF32 冲突分析。

```json
{
  "inputs": [
    "C:/Android builds/sdk-a.aar",
    "C:/Android builds/sdk-b.aar"
  ],
  "abis": ["arm64-v8a"],
  "allow_needed": ["libvendor_oem.so"]
}
```

仅 `inputs` 必填（`abis` 与 `allow_needed` 可选）。返回遵循三态退出约定（`0`=`clean`、`1`=`clash`、`2`=`unable`），`report` 包含 `summary`、`findings[]`（`SC101` ABI 漂移、`SC102` 哈希一致的安全 `pickFirsts`、`SC201` 静态 STL 混用启发式、`SC202` 缺失 `DT_NEEDED`、`SC203` 跨库强符号冲突）、`safe_pick_firsts[]`、`abi_matrix` 与 `summary_markdown`。未配置 `ANDROID_SDK_TOOLKIT_ROOT` 或版本早于 `v0.18.0` 时，优雅返回 `exit_code: 2` / `status: "unable"`，不影响既有工具。仅纯离线静态分析，不执行任何原生代码、无网络访问、宿主路径脱敏为 `<USER_HOME>`、绝不修改输入文件。

```sh
python -I -B scripts/check_so_clash.py sdk-a.aar sdk-b.aar --abi arm64-v8a
```

## 16 KB 幽灵依赖归因与本地缓存升级雷达

![15 秒剪辑转录渲染：官方 Python MCP SDK 与 CLI 对合成 4 KB 未对齐 APK 完成传递 AAR 归因、工程 file:line 定位与本地缓存 16 KB 升级检测](docs/assets/ghost-16k-mcp-demo.gif)

以上 15 秒终端转录动画由 `attribute_16kb_ghost_deps` 的实际离线运行结果渲染而成（官方 Python MCP SDK `mcp==2.3.0` stdio 与 `scripts/attribute_16kb_ghost_deps.py`，基线 `v0.5.0-preview.1` + `android-sdk-toolkit` `v0.17.0`），输入均为**合成检查夹具**（合成 4 KB 未对齐 ARM64 APK、合成 Gradle 缓存 AAR、合成 `deps.txt` 与合成工程配置文件）。MCP stdio 与 CLI 返回完全一致的 JSON 与退出码（未对齐 `1`、对齐 `0`），输入文件哈希未变。本动画为合成夹具的转录渲染，不是现场录屏、可安装构建或真机 16 KB 运行证明。[完整转录文本](docs/assets/ghost-16k-mcp-transcript.txt) · [媒体清单与 SHA-256](docs/assets/media-manifest.json)。

自 **v0.5.0-preview.1** 起，新增只读 MCP 工具 `attribute_16kb_ghost_deps`（及对应 CLI 辅助入口 `scripts/attribute_16kb_ghost_deps.py`），委托外部 `android-sdk-toolkit` `v0.17.0+` 的 [`ghost-16k`](https://github.com/LeeJUNhao791/android-sdk-toolkit/blob/main/skills/ghost-16k/SKILL.md) 检查 APK/AAB（或 `check_apk.py` JSON 报告）中未满足 16 KB 对齐的 64 位 `.so`，在只读本地 Gradle 缓存/AAR 目录中归因到 Maven 坐标，还原完整传递依赖链，定位 `gradle/libs.versions.toml` 与 `build.gradle(.kts)` 精确 `file:line` 声明，并检测本地缓存中是否已有全量 16 KB 对齐的更高版本。

```json
{
  "artifact_path": "C:/Android builds/app-release.aab",
  "deps_path": "C:/Android builds/deps.txt",
  "gradle_cache_dir": "C:/Users/example/.gradle/caches",
  "project_root": "C:/Android projects/example"
}
```

`artifact_path`（`.apk`/`.aab`）与 `page_size_report_path` 必须二选一传入。返回遵循三态退出约定（`0`=`aligned`、`1`=`unaligned`、`2`=`unable`），`report` 包含 `unaligned_so_count`、`attributions[]`（含 `so_path`、`owner_coordinate`、`dependency_chain`、`project_declaration`、`local_cache_upgrade`）及 `summary_markdown`。当未配置 `ANDROID_SDK_TOOLKIT_ROOT` 或其版本早于 `v0.17.0` 时，优雅返回 `exit_code: 2` / `status: "unable"`，不影响既有工具。仅做纯离线静态分析，不执行 Gradle、不发起网络请求、不修改工程文件，并自动将宿主路径脱敏为 `<USER_HOME>`。

```sh
python -I -B scripts/attribute_16kb_ghost_deps.py app-release.aab --deps deps.txt --gradle-cache ~/.gradle/caches --project /path/to/android-project
```

## 压缩 Gradle、NDK/CMake、KSP 与 logcat 失败日志

自 **v0.4.0-preview.1** 起，新增只读 MCP 工具 `distill_gradle_failure`（及对应 CLI 辅助入口 `scripts/distill_gradle_failure.py`），委托外部 `android-sdk-toolkit` `v0.16.0+` 的 `gradle-lens` 将 4,000+ 行构建或 `adb logcat` 噪音日志压缩为 ~25 行结构化简报，支持只读 `project_root` 工程 `file:line` 关联定位、防死循环 SHA-256 指纹与本地路径脱敏（`<USER_HOME>`）。

```json
{
  "log_path": "C:/Android builds/gradle-fail.log",
  "project_root": "C:/Android projects/example",
  "previous_fingerprint": "<可选 64 位十六进制 SHA-256>"
}
```

`log_path` 与 `log_text` 必须二选一传入。返回严格遵循三态退出约定（`0`=`clean`、`1`=`failed`、`2`=`unable`）。当未配置 `ANDROID_SDK_TOOLKIT_ROOT` 或其指向旧版 Toolkit（如固定的 `v0.14.0` 提交）时，工具会优雅返回 `exit_code: 2`、`report.status: "unable"`，不影响 `inspect_apk_16kb`、`inspect_android_project_16kb` 与 `plan_android_16kb_remediation` 的既有行为。仅做静态日志与配置分析，不执行 Gradle/CMake/`adb`，也不修改任何工程文件。

```sh
python -I -B scripts/distill_gradle_failure.py build.log --project /path/to/android-project
```

## Android/UTS 本地项目检查（源码原型）

新增 `inspect_android_project_16kb`，复用外部可信 Toolkit 检出目录，不复制整套工具。
基础 AAR 巡检已在 v0.12.0 发布，但该归档不包含新增 `--source-file` 提示参数。
源码提示和 PageGuard 规划工具使用已验证的 [Toolkit v0.14.0 `cd100c634b4e97950cb9b5da4c5e196d8cd54ce8`](https://github.com/LeeJUNhao791/android-sdk-toolkit/commit/cd100c634b4e97950cb9b5da4c5e196d8cd54ce8)，
请保持兄弟 Skill 完整，在 MCP 服务配置中添加：

```json
"env": { "ANDROID_SDK_TOOLKIT_ROOT": "C:/path/to/android-sdk-toolkit" }
```

目录必须事先存在，服务不会自动下载或安装。未配置时 APK 工具仍可用；项目工具返回
明确的工具错误。配置错误、不兼容报告、参数/预检没有 JSON 或 120 秒超时均不是通过。
本地测试也需设置该环境变量；CI 固定使用上述提交。完整操作见英文 README 对应章节。

```json
{
  "project_root": "C:/Android projects/example",
  "expected_abis": ["arm64-v8a"],
  "source_files": ["app/src/main/cpp/pages.cpp"]
}
```

仅 `project_root` 必填。AAR 范围为 `app/libs/*.aar` 及
`uni_modules/*/utssdk/app-android/libs/*.aar` 的直接文件。可选 ABI 要求适用于每个 AAR，
包括纯 Java AAR。完整 `report` 和 `exit_code` 保持 CLI 的四种结果：通过 0、失败 1、
无效输入 2、无匹配 3；无效优先，保留其他 AAR 结果、相对路径与 AAR/SO 摘要。
无匹配不代表通过；`elf64_count: 0` 不代表完成 64 位对齐验证。AAR 不证明 APK ZIP 对齐。

`source_files` 只读检查明确指定的项目内 UTF-8 C/C++ 文件，统一使用 `/` 分隔符，
不递归搜索。最多 100 个请求、每文件 1 MiB、总计 2000 条提示；越界路径、父目录穿越及
项目根目录以下的符号链接/重解析点无效。`source_advisories` 提供源码摘要、行号和规则，
针对明确的 4096 页大小定义及有上下文的页地址对齐表达式；普通缓冲区、注释、字符串内
的 4096 不会一律报警。提示不改变 AAR 通过、失败或无匹配结果；源码输入无效则整体无效，
并保留 AAR 结果。省略源码文件时，原有项目 JSON 格式保持不变。

这些词法提示需人工复核，不证明缺陷、源码安全或 16 KB 运行兼容性。别名、多行表达式、
原始字符串和程序语义可能漏报或误判。不生成或应用补丁，不修复闭源 AAR；应基于摘要
要求供应商整改。工具不构建、不下载、不修改输入、不写输出文件；最终 APK 打包及设备/JNI
运行另行验证。官方 stdio 测试使用明确标注的合成夹具，并对比完整 CLI 报告与输入摘要。

## 根据显式证据生成修复建议

[PageGuard 修复建议](docs/pageguard-planner.zh-CN.md)：新增只读工具
`plan_android_16kb_remediation` 对照 APK/AAB 与提供的 AAR、源码证据，返回
供审阅的 CMake 补丁文本。需要兼容 Toolkit，不改选中工程，静态结果不证明真机兼容性。
