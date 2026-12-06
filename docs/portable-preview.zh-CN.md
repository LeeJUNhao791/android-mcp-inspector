# PageGuard 双仓库源码预览包

[English](https://github.com/LeeJUNhao791/android-mcp-inspector/blob/main/docs/portable-preview.md)

此预览包将 Android MCP Inspector 与兼容的 Android SDK Toolkit 源码放在一起。
它是源码 ZIP，不是正式发布、注册表软件包或自带运行环境的可执行程序。
Python 和固定版本的 MCP 依赖需要单独准备。静态检查无需 Android SDK、Gradle
构建、设备、账号、API Key 或模型下载。

包内包含 `android-mcp-inspector/`、`android-sdk-toolkit/`、中英文说明和
`bundle-manifest.json`。清单记录两个仓库的精确 Git 提交及其余每个文件的
SHA-256；ZIP 旁的 `SHA256SUMS` 记录整个压缩包的 SHA-256。请保留两个目录及
Toolkit 内的同级 Skills。两个仓库的 MIT `LICENSE`、Inspector 已有的 APK
检查器副本及 README 中的来源说明均保留。

## 2026 年 12 月规划工具候选包

v0.3.0 源码候选包在既有检查工具之外加入
`plan_android_16kb_remediation`，通过配套 Toolkit 返回完整 APK/AAB 报告和
仅供审阅的 CMake 补丁文本。输入、输出与证据边界见
[规划工具说明](https://github.com/LeeJUNhao791/android-mcp-inspector/blob/main/docs/pageguard-planner.zh-CN.md)。
下文的准备方法仍适用；请将带日期的示例目录换成实际解压根目录。
每个包的清单记录其精确源码提交。

新工具已通过官方 Python MCP SDK 与直接 CLI 的完整报告对照，覆盖本轮编译的
JNI 字节及固定版本公共 AAR。使用的 APK/AAB 载体是合成检查封装，不是可安装应用。
下文历史 Codex 和桌面验收针对旧工具及旧快照，不能代表新规划工具的设备或桌面验收。

## 解压与准备

先将 ZIP 哈希与单独提供的 `SHA256SUMS` 核对。PowerShell 可用
`Get-FileHash <zip> -Algorithm SHA256`，Linux 可用 `sha256sum -c SHA256SUMS`。
解压到开发工作区以外的全新目录，路径可以包含空格。

已验证环境为 Windows、Python 3.11.4 或 3.12.7、MCP 2.3.0。精确的 MCP 运行依赖闭包在
`android-mcp-inspector/requirements-portable.txt` 中，Windows 共 29 个发行包，
其中 `pywin32` 只在 Windows 安装。Inspector 要求 Python 3.11+；其他 Python
版本和平台仍需单独验证。下面的 Linux 命令是等价使用方法，不代表已完成 Linux 验收。

Windows PowerShell，在解压后的根目录运行：

```powershell
Set-Location 'C:/PageGuard/pageguard-preview-2026.11.29.1'
$pageguardEnv = Join-Path (Split-Path $PWD -Parent) 'pageguard-venv'
python -m venv $pageguardEnv
$pageguardPython = Join-Path $pageguardEnv 'Scripts/python.exe'
& $pageguardPython -m pip install -r android-mcp-inspector/requirements-portable.txt
& $pageguardPython -m pip check
$env:ANDROID_SDK_TOOLKIT_ROOT = 'android-sdk-toolkit'
& $pageguardPython -B android-mcp-inspector/server.py
```

最后一条命令启动标准 MCP stdio 服务并等待客户端，不会出现交互式命令提示。
配置客户端前先停止该进程。首次安装依赖可能需要网络，检查过程本身可以离线。
如果已有经过批准、版本与清单一致的 Python 环境，可以跳过创建环境和安装步骤，
直接选择该 Python。已有本地 wheel 缓存时可使用 pip 标准参数
`--no-index --find-links <wheel目录>`；预览包不含 wheel 和 Python 运行环境。

Linux，在解压后的根目录运行：

```sh
python3 -m venv ../pageguard-venv
../pageguard-venv/bin/python -m pip install -r android-mcp-inspector/requirements-portable.txt
../pageguard-venv/bin/python -m pip check
ANDROID_SDK_TOOLKIT_ROOT=android-sdk-toolkit ../pageguard-venv/bin/python -B android-mcp-inspector/server.py
```

## 连接标准 stdio 客户端

以 Codex 为例，设置本地服务，并将 `cwd` 指向解压后的根目录。替换以下两个示例
目录即可。本说明不会直接修改客户端配置。

```toml
[mcp_servers.pageguard_preview]
command = "C:/PageGuard/pageguard-venv/Scripts/python.exe"
args = ["-B", "android-mcp-inspector/server.py"]
cwd = "C:/PageGuard/pageguard-preview-2026.11.29.1"

[mcp_servers.pageguard_preview.env]
ANDROID_SDK_TOOLKIT_ROOT = "android-sdk-toolkit"
```

此前 Codex CLI 已分别验证预览配置和已安装配置的七组合成场景，完整报告均与
直接 CLI 一致。2026-11-29，现有桌面聊天实际完成 Android/UTS 各一次默认检查
和一次要求 arm64 的检查：四次完整 JSON 与退出码均和当轮 CLI 一致，106 个
选定输入/运行文件摘要未变化。该结果对应已安装的 `2026.11.28.1` 源码快照：
Inspector `007ac7512db3da4599725ccc6c3d4b38e3389869`、Toolkit
`a17b3a730ffa9090d741d8edd938afeb026d0774`，不表示已安装本轮候选文档提交。
本地候选是独立源码包；无需替换已有安装或修改全局配置。

Toolkit 配置是相对服务进程工作目录解析的、受信任的可执行源码路径，不是项目
输入。不要采用待检查项目提供的不可信 Toolkit 路径。若客户端不支持 `cwd`，
请把 `server.py` 和 `ANDROID_SDK_TOOLKIT_ROOT` 都改成绝对路径。其他标准 stdio
客户端使用相同的启动命令、参数、工作目录和环境变量，无需改服务代码或全局安装。

## 试用合成项目

完成准备后，在解压根目录生成合成输入，放在预览包外：

```powershell
& $pageguardPython -B android-mcp-inspector/examples/make_project_trial.py '../synthetic-projects'
& $pageguardPython -I -B android-sdk-toolkit/skills/android-project-check/scripts/check_project.py '../synthetic-projects/pass' --source-file pages.cpp --output-dir '../synthetic-pass-evidence'
```

重试时使用新的输出目录。CLI 将完整 JSON 输出到标准输出，同时在证据目录生成
`report.json` 和中英双语供应商草稿 `report.md`。MCP 工具只读，返回相同的完整
报告和 `exit_code`，不写文件。通过 MCP 调用 `inspect_android_project_16kb`：

```json
{
  "project_root": "C:/PageGuard/synthetic-projects/pass",
  "source_files": ["pages.cpp"]
}
```

以上输入均为合成样例。`PAGE_SIZE 4096` 定义产生一条建议，普通
`char buffer[4096]` 不产生建议。建议不改变 AAR 状态，也不证明源代码缺陷或
运行兼容性；无法据此修复闭源 AAR。不会生成或应用补丁。

| 项目目录 | 退出码 / 报告状态 | 含义 |
| --- | --- | --- |
| `pass` | `0` / `pass` | 合成 ARM64 ELF LOAD 对齐通过 |
| `fail` | `1` / `fail` | 合成 ELF 的 `p_align=4096` |
| `invalid` | `2` / `invalid` | 故意损坏的 AAR |
| `no-matches` | `3` / `no_matches` | 未发现 AAR，不代表通过 |
| `java-only` | `0` / `pass`，`elf64_count=0` | 未评估任何 64 位 ELF |

给 `java-only` 增加 `expected_abis: ["arm64-v8a"]` 会失败。缺少 Toolkit
配置会返回 MCP 工具错误，不会伪装成扫描报告。以上仅为静态 AAR 检查；最终 APK
ZIP 对齐、安装以及 16 KB Android 设备上的 JNI 行为需要另行验证。
Toolkit v0.12.0 发布 ZIP 不含 `--source-file`，请使用预览包中配套的源码。

从解压后的 Inspector 目录运行现有协议测试，可比较合成输入的完整 CLI 报告与
真实 MCP stdio 返回结果（打包回归测试还需要 Git）：

```powershell
Push-Location android-mcp-inspector
# 测试会在临时工作目录启动服务子进程。
$env:ANDROID_SDK_TOOLKIT_ROOT = (Resolve-Path '../android-sdk-toolkit').Path
& $pageguardPython -B -m unittest discover -s tests -v
& $pageguardPython -B -m unittest discover -s vendor/apk-page-size-check/tests -v
Pop-Location
```

## 检查自己的项目前

请选择直接包含 `app/libs/*.aar` 或
`uni_modules/*/utssdk/app-android/libs/*.aar` 的项目根目录。扫描器不会递归
搜索任意依赖缓存或项目布局；仓库中的实际项目可能位于 `demo/`，此时把仓库
根目录传入会得到 `no_matches`（退出码 3），不代表通过。C/C++ 文件须通过
项目相对路径 `source_files` 明确指定，不会递归搜索源码。

2026-11-28 的只读试用检查了已有 Android 和 uni-app UTS 项目中的 AAR。
两者均不含 `.so`，返回 `pass`，但 `elf64_count: 0`，因此没有证明原生库的 16 KB 兼容性；
要求 `arm64-v8a` 后，两者均因缺少 ABI 返回 `fail`。仅在每个 AAR 都必须包含
指定 ABI 时使用 `expected_abis`；纯 Java AAR 可以通过归档检查而没有任何
64 位 ELF 验证。六次试用通过官方 MCP SDK stdio 返回的完整报告均与直接
CLI 一致，输入摘要未变化。这与 Codex 桌面验收、最终 APK 打包及设备运行
验证分别记录。该 UTS AAR 是项目自有的模拟扫描器，不是实际扫码硬件或原生兼容性的证据。

历史预览基线为 Inspector `361ccd0` 和 Toolkit `b86fe6b`。
Inspector [v0.2.0-preview.1](https://github.com/LeeJUNhao791/android-mcp-inspector/releases/tag/v0.2.0-preview.1)
现已发布，已有 ZIP 和清单保持不变。上面的 `2026.11.29.1` 目录仍是本地候选示例，
每份 ZIP 的精确源码版本以其 `bundle-manifest.json` 为准。当前 v0.3.0 候选版及 CI
配套 Toolkit `e8db80be81c7329c2228928a4d52c0df6da9a51e`（v0.14.0 源码候选版），
包含 PageGuard 及只读 CMake 补丁预览。以前带日期的预览包保持不变；两个候选版均尚未正式发布。

## 重新制作源码预览包

维护者需要 Git 和两个干净且已提交的仓库；ZIP 使用者不需要 Git。在 Inspector
根目录运行，并传入已检查的 Toolkit 源码目录：

```sh
python -B scripts/build_portable.py --toolkit ../android-sdk-toolkit --version 0.3.0 --output-dir ../pageguard-package
```

打包脚本只使用标准库，通过 `git -c core.autocrlf=false archive` 读取已提交、
受版本管理的文件，保留 Unix shell 脚本字节和文件权限。源码存在修改、未跟踪
文件或输出目录已存在时会拒绝打包。Git 忽略的本地文件不会进入包中。打包前请
检查受版本管理的文件：凭据、私有输入、AAR、node_modules、运行环境和构建产物
不得提交。脚本不会自行加入运行环境、合成归档、私有路径或下载依赖。ZIP 文件顺序
和时间戳固定；逐文件清单不包含清单自身。该操作只制作本地预览，不创建标签、
正式发布、注册表条目或新仓库。
