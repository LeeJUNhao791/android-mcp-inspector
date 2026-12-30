# Android MCP Inspector

[![CI](https://github.com/LeeJUNhao791/android-mcp-inspector/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/LeeJUNhao791/android-mcp-inspector/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/LeeJUNhao791/android-mcp-inspector)](https://github.com/LeeJUNhao791/android-mcp-inspector/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[English](README.md)

本地 MCP 服务，检查 Android 工程与 APK 是否满足 16 KB 对齐要求，并将原生库追溯到候选 AAR。stdio 工具 `inspect_apk_16kb` 检查你拥有或获准检查的 APK 的 ELF 段与 ZIP 布局。

当前版本：**v0.7.0**（新增只读工具 `check_kmp_16kb` 对接 `android-sdk-toolkit` `v0.19.0+`，同时提供 `check_so_clash` 对接 `v0.18.0+`、`attribute_16kb_ghost_deps` 对接 `v0.17.0+`、`distill_gradle_failure` 对接 `v0.16.0+`，并保留 **v0.3.0** 与 [Toolkit `cd100c634b4e97950cb9b5da4c5e196d8cd54ce8`](https://github.com/LeeJUNhao791/android-sdk-toolkit/commit/cd100c634b4e97950cb9b5da4c5e196d8cd54ce8) 的兼容）。详见 [CHANGELOG.md](CHANGELOG.md) · [SECURITY.md](SECURITY.md)。

## MCP 工具一览

全部 7 个 stdio MCP 工具均严格**只读**（`readOnlyHint: true`、`openWorldHint: false`），100% 离线运行，零 Gradle/CMake 执行且绝不修改输入：

| MCP 工具 | CLI 辅助入口 / Skill | 最低 Toolkit 版本 | 能力范围与退出码 |
| --- | --- | --- | --- |
| `inspect_apk_16kb` | 内置 `vendor/apk-page-size-check` | 内置（无需外部） | APK 16 KB ELF64 与 ZIP 对齐检查 + AAR/strip 链溯源（`0` pass、`1` fail、`2` invalid、`3` not_applicable） |
| `inspect_android_project_16kb` | `android-project-check` | `v0.14.0+` | 本地 Android/UTS 工程 AAR 16 KB 巡检 + C/C++ 源码提示（`0` pass、`1` fail、`2` invalid、`3` no_matches） |
| `plan_android_16kb_remediation` | `pageguard` | `v0.14.0+` | 基于显式证据的 APK/AAB 归因与仅供审阅的 CMake 补丁预览（`0`/`1`/`2`/`3`） |
| `distill_gradle_failure` | `scripts/distill_gradle_failure.py`（`gradle-lens`） | `v0.16.0+` | 压缩 Gradle/NDK/KSP/logcat 噪音日志为 ~25 行根因简报与 SHA-256 防死循环指纹（`0` clean、`1` failed、`2` unable） |
| `attribute_16kb_ghost_deps` | `scripts/attribute_16kb_ghost_deps.py`（`ghost-16k`） | `v0.17.0+` | 4 KB `.so` 幽灵依赖 Maven 归因、`file:line` 定位与本地缓存 16 KB 升级雷达（`0` aligned、`1` unaligned、`2` unable） |
| `check_so_clash` | `scripts/check_so_clash.py`（`so-clash`） | `v0.18.0+` | `.so` ABI 漂移（`SC101`）、安全 `pickFirsts`（`SC102`）、STL 混用（`SC201`）、缺失 `DT_NEEDED`（`SC202`）、强符号冲突（`SC203`）（`0` clean、`1` clash、`2` unable） |
| `check_kmp_16kb` | `scripts/check_kmp_16kb.py`（`kmp-16k`） | `v0.19.0+` | AGP 9.0 + KMP 插件/版本门禁、cinterop/CMake 16 KB 链接参数、ELF64 `PT_LOAD`、`.aab` ZIP 与纯标准库 protobuf `BundleConfig.pb` 解析（`KM101`–`KM303`，支持 `fail_on`）（`0` clean、`1` blocked、`2` unable） |

## 从受控真实 Gradle 流程开始

[五分钟源码上手](docs/five-minute-guide.zh-CN.md) · [首次使用反馈](docs/feedback-template.md)

![剪辑转录渲染：受控 Gradle APK/AAB 构建、仅供审阅补丁、副本重建与静态复扫](docs/assets/gradle-demo.gif)

基于公开源码组装的受控 Gradle 样例，刻意加入 4 KB 链接器覆盖参数以验证修复闭环；WebRTC 150 本身已合规。APK/AAB 均由 Gradle 实际构建产出。上方 15 秒剪辑转录渲染并非现场录屏；缓存构建实际耗时 82.59 秒 / 44.20 秒。[固定源码、复现方法与边界](docs/five-minute-guide.zh-CN.md#本次真实运行证明了什么)。

## PageGuard：15 秒项目检查演示

![Windows 实际录屏：直接运行 CLI 与官方 Python MCP SDK 检查同一组合成 AAR 和 C++ 样例](docs/assets/pageguard-demo.gif)

CLI 与通过 stdio 调用的官方 Python MCP SDK 返回完全一致的完整报告：合成 ELF 的 `p_align=4096`，显式的 C++ 页大小定义产生一条提示。这是实际工具运行录屏，不是 Codex 界面录屏，也不是可安装应用测试。

**从这里开始：**[Windows 双仓库源码 ZIP 上手](docs/portable-preview.zh-CN.md)。已在 Windows 完成干净解压与缓存依赖安装验收；Linux 全新安装尚未独立验收。静态 AAR/源码检查不证明最终 APK ZIP 对齐、安装、JNI 或 16 KB 真机行为，也不应用任何补丁。[录屏来源与 SHA-256](docs/assets/media-manifest.json)。

![真实 MCP stdio 调用：MediaPipe APK 静态检查返回 pass，且与完整 CLI 报告一致](docs/assets/inspector-demo.png)

2026-11-26 使用官方 Python MCP 客户端调用本地服务的实际输出可视化。真实 MediaPipe 调试 APK 通过了静态对齐检查；真机运行行为需另行测试。[复现调用并核验输入哈希](docs/assets/demo.md)。

## 安装与自检

如需包含兼容 Toolkit 的双仓库源码 ZIP、精确固定的 MCP 依赖
以及无需安装 Android SDK 的准备步骤，请参见 [PageGuard 便携源码预览包](docs/portable-preview.zh-CN.md)。
该本地预览包与已发布的正式版本相互独立。

请使用 Python 3.11 或更高版本。在仓库根目录执行以下命令，并将虚拟环境建在仓库检出目录之外。

Windows（PowerShell）

```powershell
$inspectorEnv = Join-Path $env:TEMP 'android-mcp-inspector-venv'
python -m venv $inspectorEnv
$inspectorPython = Join-Path $inspectorEnv 'Scripts/python.exe'
& $inspectorPython -m pip install -r requirements.txt
# 项目检查与修复规划测试还需要下文所述的固定版本 Toolkit 检出目录。
$env:ANDROID_SDK_TOOLKIT_ROOT = 'C:/path/to/android-sdk-toolkit'
& $inspectorPython -B -m unittest discover -s tests -v
```

Ubuntu

```bash
python3 -m venv ~/.venvs/android-mcp-inspector
~/.venvs/android-mcp-inspector/bin/python -m pip install -r requirements.txt
# 项目检查与修复规划测试还需要下文所述的固定版本 Toolkit 检出目录。
export ANDROID_SDK_TOOLKIT_ROOT=/path/to/android-sdk-toolkit
~/.venvs/android-mcp-inspector/bin/python -B -m unittest discover -s tests -v
```

冒烟测试通过 [官方 Python MCP 客户端的 stdio 传输](https://py.sdk.modelcontextprotocol.io/client/transports/#stdio) 启动服务，并在合成夹具上将完整响应与 CLI 直接运行输出逐项比对。

## 接入客户端

配置本地 stdio 服务时，将虚拟环境中的 Python 可执行文件设为启动命令，并将 `server.py` 设为唯一参数。

### VS Code 编辑器管理的 MCP

在 VS Code 中打开本仓库目录，新增如下 `.vscode/mcp.json`，并将 `command` 替换为你虚拟环境中 Python 可执行文件的完整绝对路径。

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

在命令面板打开 **MCP: List Servers** 启动 `android-mcp-inspector`。编辑器托管配置与 Copilot 转发说明详见 Microsoft 的 [MCP 配置参考](https://code.visualstudio.com/docs/agents/reference/mcp-configuration#editor-managed-configuration-for-local-harness-compatibility)。

### 使用 `mcpServers` 的客户端

Python 可执行文件与 `server.py` 均请填写绝对路径。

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

## 试用合成样例

`v0.1.1` 及更高版本的源码归档均包含此示例。

在仓库根目录使用 Python 3.11 或更高版本，将测试归档生成到一个尚不存在的新目录中。生成器仅依赖标准库与内置测试夹具，可完全离线运行。

```powershell
python -B examples/make_trial.py 'C:/Temp/Android MCP Trial'
```

该示例会生成 `trial.apk`、`device.aar`、`decoy.aar` 和 `aar-manifest.json`。两个 AAR 均含有 `jni/arm64-v8a/libdevice.so`，但只有 `device.aar` 的字节与 APK 条目一致。合成归档仅供静态检查使用。

使用以下输入调用 `inspect_apk_16kb`（若生成时更换了目录，请同步修改两处路径）。

```json
{
  "apk_path": "C:/Temp/Android MCP Trial/trial.apk",
  "aar_manifest": "C:/Temp/Android MCP Trial/aar-manifest.json"
}
```

返回响应包含以下关键字段值：

| 字段 | 预期值 |
| --- | --- |
| `exit_code`、`report.status`、`report.page_size` | `1`、`fail`、`16384` |
| `report.libraries[0]` 中的 `entry`、`elf`、`zip`、`zip_data_offset` | `lib/arm64-v8a/libdevice.so`、`fail`、`pass`、`16384` |
| `load_issues[0].p_align` | `4096` |
| `origin.status`、`origin.candidates[0].coordinate` | `single_candidate`、`example:device-native:1` |
| `origin.sha256` | `7240b15ae351fa6c080791c11a763db475d3286c134d956ac6b8cf38adac5b88` |

## 验证真实 MediaPipe APK

构建 Google 的 Image Classification 示例工程，并用已发布的 Inspector CLI 与 MCP 服务检查其 debug APK。请按照 [MediaPipe 验证指南](examples/mediapipe.zh-CN.md) 操作。

## 调用工具检查自有 APK

传入运行该服务所在机器上的 APK 绝对路径。两个可选清单输入须来自与该 APK 同一次构建；若提供了 `native_provenance`，必须同时提供 `aar_manifest`。

```json
{
  "apk_path": "C:/Android builds/app-debug.apk",
  "aar_manifest": "C:/Android builds/resolved aars.json",
  "native_provenance": "C:/Android builds/native provenance.json"
}
```

结构化响应包含 `exit_code` 与 `report`，由底层检查器提供退出码与完整 JSON 报告。检查器的全部四种结论都会作为正常工具结果返回。

| 退出码 | 报告状态 | 含义 |
| --- | --- | --- |
| 0 | `pass` | 已检查的库满足适用的对齐检查。 |
| 1 | `fail` | 至少一个已检查库未通过 ELF 或 ZIP 对齐检查。 |
| 2 | `invalid` | APK 或附带输入被检查器拒绝。 |
| 3 | `not_applicable` | 未发现 arm64-v8a 或 x86_64 共享库，且所有适用的 ZIP 对齐检查均已通过。 |

当具备溯源条件时，报告会保留 `single_candidate`、`multiple_candidates` 或 `unknown` 状态，并在检查器给出证据方法时标明匹配依据。

## 检查本地 Android/UTS 项目（源码原型）

`inspect_android_project_16kb` 会委托给**外部受信任的 Toolkit 检出目录**执行。
基础 AAR 扫描器随 Toolkit v0.12.0 发布，但该已发布归档
不包含 `--source-file` 源码提示参数。请使用经测试验证的 [Toolkit v0.14.0 `cd100c634b4e97950cb9b5da4c5e196d8cd54ce8`](https://github.com/LeeJUNhao791/android-sdk-toolkit/commit/cd100c634b4e97950cb9b5da4c5e196d8cd54ce8)
以同时支持源码提示与 PageGuard 修复规划工具。
请保留其同级兄弟 Skills 目录完整，并在客户端的
MCP 服务配置中（与 `command` 和 `args` 同级）为服务进程传入
该检出根目录的绝对路径，例如：

```json
"env": { "ANDROID_SDK_TOOLKIT_ROOT": "C:/path/to/android-sdk-toolkit" }
```

该检出目录必须事先存在；MCP 服务绝不会自动克隆、安装或下载。
未配置该目录时，仅有 APK 检查工具可用。缺少配置、报告格式不兼容、
无 JSON 输出的参数/预检失败以及扫描超时均会作为工具错误返回，
绝不会被当作通过的项目报告。项目检查子进程设有 120 秒超时。
原有的 APK 检查工具与内置检查器保持不变。

使用以下参数调用 `inspect_android_project_16kb`：

```json
{
  "project_root": "C:/Android projects/example",
  "expected_abis": ["arm64-v8a"],
  "source_files": ["app/src/main/cpp/pages.cpp"]
}
```

仅 `project_root` 为必填项。AAR 扫描范围限定为直接路径
`app/libs/*.aar` 与 `uni_modules/*/utssdk/app-android/libs/*.aar`。
可选的 `expected_abis` 要求**每一个** AAR（包括纯 Java AAR）都包含所列 ABI。
响应完整保留 CLI 的 `report` 与 `exit_code`：
`pass`=0、`fail`=1、`invalid`=2、`no_matches`=3。输入无效优先级最高；
其余合法 AAR 的结果以及相对路径、AAR/SO SHA-256 仍会保留。
`no_matches` 不代表通过；`elf64_count: 0` 的纯 Java/32 位 AAR 并无
64 位 ELF 对齐证明。AAR 的 ZIP 布局也不证明最终 APK 的 ZIP 对齐。

可选的 `source_files` 显式指定项目内采用 POSIX `/` 分隔符的 UTF-8 C/C++ 相对路径，
不做递归源码搜索。单次最多允许 100 个文件请求、
单文件上限 1 MiB、总计最多 2000 条提示。路径穿越、外部路径以及
根目录以下的符号链接/重解析点均视为无效输入。独立的 `source_advisories`
字段记录文件哈希，并针对显式 4096 页大小定义与带上下文的页对齐字面量
给出行号与规则提示。普通 4096 缓冲区、注释以及引号内字符串
均会被忽略。提示绝不会改变 AAR 的 pass/fail/no_matches 结论；无效的
源码输入会返回 invalid 并保留 AAR 检查结果。未传入 `source_files` 时，
原有的 Toolkit 项目报告 JSON 结构保持完全不变。

这些窄范围词法启发式规则仅供参考提示，不能证明存在缺陷、源码安全
或 16 KB 运行时行为；它们可能漏检或误判别名、跨行表达式、
原始字符串与程序语义。工具不生成也不应用补丁；闭源
AAR 需依据报告中的哈希交由供应商整改。该 MCP 工具
不执行构建、不下载网络资源、不修改输入文件，也不写任何输出文件。最终 APK
打包以及真机/JNI 运行时表现仍需单独验证。

如需直接通过 CLI 复现相同报告：

```sh
python -I -B /path/to/android-sdk-toolkit/skills/android-project-check/scripts/check_project.py --expect-abi=arm64-v8a --source-file=app/src/main/cpp/pages.cpp -- /path/to/project
```

官方 stdio 测试会完整比对 pass、fail、no_matches、invalid、无 ELF、
源码提示以及配置缺失等场景的项目 CLI 报告，并校验输入哈希
与只读快照。测试夹具均为合成数据，并非可安装的
Android 构建产物。CI 会固定检出上文指定的 Toolkit 提交版本。

## 反馈

首次运行合成样例的使用反馈欢迎回复至 [Issue #3](https://github.com/LeeJUNhao791/android-mcp-inspector/issues/3)。提交可复现缺陷请使用 [Bug 报告模板](https://github.com/LeeJUNhao791/android-mcp-inspector/issues/new?template=bug_report.md)，移除私有路径并提供合成或可公开分发的输入。

## 上游代码

内置检查器及其 CLI 测试源自 [Android SDK Toolkit v0.8.0](https://github.com/LeeJUNhao791/android-sdk-toolkit/tree/dbd640e7b4ccd8a87beb8ca1ed21be3b301b979c/skills/apk-page-size-check)，受本仓库包含的 [MIT 许可证](LICENSE) 保护。单独运行上游 CLI 测试套件可执行 `python -B -m unittest discover -s vendor/apk-page-size-check/tests -v`。

## 参与贡献与安全策略

缺陷报告要素、开发检查与拉取请求说明请参见[贡献指南](CONTRIBUTING.md)；受支持版本、只读边界与漏洞私密上报方式请参见 [SECURITY.md](SECURITY.md)。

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

自 **v0.4.0-preview.1** 起，新增只读 MCP 工具 `distill_gradle_failure`（及对应 CLI 辅助入口 `scripts/distill_gradle_failure.py`），委托外部 `android-sdk-toolkit` `v0.16.0+` 的 [`gradle-lens`](https://github.com/LeeJUNhao791/android-sdk-toolkit/blob/main/skills/gradle-lens/SKILL.md) 将 4,000+ 行构建或 `adb logcat` 噪音日志压缩为 ~25 行结构化简报，支持只读 `project_root` 工程 `file:line` 关联定位、防死循环 SHA-256 指纹与本地路径自动脱敏（`<USER_HOME>`）。

```json
{
  "log_path": "C:/Android builds/gradle-fail.log",
  "project_root": "C:/Android projects/example",
  "previous_fingerprint": "<可选 64 位十六进制 SHA-256>"
}
```

`log_path` 与内联 `log_text` 必须二选一传入。响应严格保留三态退出约定（`0` = `clean`、`1` = `failed`、`2` = `unable`）。当未配置 `ANDROID_SDK_TOOLKIT_ROOT` 或其指向旧版 Toolkit 检出目录（如固定的 `v0.14.0` 提交）时，`distill_gradle_failure` 会优雅返回 `exit_code: 2` 与 `report.status: "unable"`，不影响 `inspect_apk_16kb`、`inspect_android_project_16kb` 或 `plan_android_16kb_remediation` 的既有行为。仅做静态日志与配置分析，绝不执行 Gradle、CMake 与 `adb`，也不修改任何工程文件。

```sh
python -I -B scripts/distill_gradle_failure.py build.log --project /path/to/android-project
```

## 根据显式证据生成修复建议

[PageGuard 修复建议工具](docs/pageguard-planner.zh-CN.md)：增量只读工具
`plan_android_16kb_remediation` 将 APK/AAB 中的原生库与所提供的 AAR
及源码证据逐一比对，返回仅供审阅的 CMake 补丁文本。该工具需要
兼容版本的 Toolkit 检出目录，绝不修改所选工程；静态分析结果
不构成真机运行兼容性证明。
