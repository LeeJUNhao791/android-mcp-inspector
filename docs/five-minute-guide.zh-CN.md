# 五分钟拿到首份 PageGuard 报告

[English](five-minute-guide.md) · [15 秒 Gradle 回放](assets/gradle-demo.gif) · [反馈模板](feedback-template.md)

先检查已有且获准检查的 APK/AAB，或使用下面明确标注的合成样例。“五分钟”指 **Python、依赖和源码准备好后**的首份报告目标，不包含冷下载 Android SDK/Gradle/NDK，也不包含完整应用构建。

## 1. 准备固定源码

使用新的短父目录，例如 `C:/pg-src`。Windows 深路径可能在命令执行前就失败。本指南在 Windows 复演；[便携预览指南](portable-preview.zh-CN.md)提供 Linux 准备方法，但不宣称 Linux 已验收。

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

Inspector 固定到**文档复现辅助提交**，服务端/检查器字节与实测运行基线 `488e19aab4583728b8b6b48b5913b523f0aa9b60` 一致；Toolkit 使用上面的实测提交。本指南和回放在辅助提交之后加入。既有正式预览 ZIP 未被替换，也不包含这个新样例。

已用 Python 3.11.4、MCP 2.3.0 检查准备流程。新建外部虚拟环境、按固定依赖安装并自检通过，使用宿主缓存/网络；这不等于干净机器或完全离线安装。也可以把 `pageguard-env` 换成已获准且符合固定依赖的环境。静态检查无需 Android SDK。

## 2. 生成首份报告

在上面的父目录运行，合成项目会建在两个源码仓库之外：

```powershell
& $pageguardPython -B android-mcp-inspector/examples/make_project_trial.py 'synthetic-projects'
& $pageguardPython -I -B android-sdk-toolkit/skills/android-project-check/scripts/check_project.py 'synthetic-projects/pass' --source-file pages.cpp --output-dir 'synthetic-pass-report'
```

预期退出 **0**，得到 `report.json` 和中英双语 `report.md`。报告为 `status: "pass"`，包含一个合成 ELF64 库，以及 `pages.cpp:2` 的一条 `page_size_definition` 建议。建议不会改变 AAR 状态。这些是**合成检查样例**，不是 Gradle 应用或设备证据。重试请换新的样例及输出目录；已有数据会被保留。

检查自己拥有或获准检查的实际 APK/AAB 时，选择绝对输入路径和新的输出路径，并先确保输出父目录存在：

```powershell
& $pageguardPython -I -B android-sdk-toolkit/skills/apk-page-size-check/scripts/pageguard.py 'C:/build/app.apk' --output-dir 'C:/reports/new-app-preview'
```

退出码/报告对应关系为 `0/pass`、`1/fail`、`2/invalid`、`3/not_applicable`。检查失败属于业务结果。请查看 `libraries`、`origin` 和 `remediation`；没有候选 AAR、依赖和源码证据时，归因可以保持未知，也不能据此生成源码补丁。APK ELF/ZIP、AAB ELF 和设备行为是不同检查。

## 3. 通过 MCP 使用同一规划工具

给已有本地 stdio 客户端配置实际绝对路径：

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

调用 `plan_android_16kb_remediation`，传入产物，以及可用时来自同次构建的证据：

```json
{
  "artifact_path":"C:/build/app.apk",
  "aar_manifest":"C:/build/resolved-aars.json",
  "source_map":"C:/build/source-map.json"
}
```

只有 `artifact_path` 必填。工具返回 `exit_code`、完整 `report` 和 `patch_previews`，不会应用补丁或运行 Gradle。输入输出规则见[规划工具契约](pageguard-planner.zh-CN.md)。要保留报告与补丁文件，请另用 CLI 和新的输出目录。

## 4. 复现受控真实 Gradle 闭环（可选）

按[纯源码 Gradle 样例](examples/README.zh-CN.md)执行固定版本获取、实际 APK/AAB 构建、同次已解析 AAR 导出、精确 stripped 输出映射、仅副本补丁审阅、哈希检查、重建和复扫。

这是用公开源码组装的**受控真实 Gradle 工程**。范围很窄的 CMake 样例刻意在 **NDK r28 下加入明确的 4 KB linker override** 来验证修复闭环；不是在未经修改的公共应用中发现了缺陷。WebRTC `150.7871.01` 在此例本来就通过，未被修复。这里全部 APK/AAB 都由 Gradle 生成，不是合成 ZIP。

文档辅助脚本拒绝已有目标目录和源码仓库内的目标目录。使用步骤 1 所固定 Inspector 提交中的脚本。这个独立样例需要 JDK 17、SDK 35、Gradle 8.13、AGP 8.13.1、NDK 28.2.13676358、CMake 3.22.1。它保留 MIT 工作流许可，并下载固定的 Apache-2.0 NDK 样例源码、核对 SHA-256；不分发原生二进制或密钥。

## 本次真实运行证明了什么

| 阶段 | 2026-12-06 实测结果 |
| --- | --- |
| 基线真实 debug APK 与 AAB | `fail`，退出 1；`hello-jni` ELF 为 4 KB；一个范围很窄的 `rebuild_owned_source` 预览 |
| 原本合规的 WebRTC 库 | AAR/原生字节匹配；加入同次已解析依赖清单后为 `single_candidate`、来源类型 `maven` |
| 正常 strip 反例 | prestrip 与打包字节不同：`needs_evidence`，无补丁 |
| 审阅后只给副本应用补丁，再 clean Gradle 构建 | APK/AAB `pass`，退出 0；不再生成补丁 |
| 官方 MCP SDK 2.3.0 | 四份完整 CLI 报告和补丁预览均一致；输入未改变 |
| 独立 bundletool 1.18.1 步骤 | after AAB 验证通过；使用 debug 签名生成的 universal APK 静态 ELF/ZIP 检查通过 |

正常 AGP 符号 strip 始终开启。映射指向与打包字节相同的 `stripped_native_libs` 输出，不是较大的 CMake prestrip 输出。这是有哈希核对的本地声明，编译器来源和所有权仍未认证。签名、时间戳及绝对调试路径等可能导致独立构建的产物哈希不同。

Windows 上只在新副本应用已审阅补丁，使用 `git -c core.autocrlf=false apply --check` 和 `apply`。保留 UTF-8/LF，并在构建前核对 CMake 哈希是否等于 `expected_after_sha256`。记录的 after 哈希是 `a8566f4e76359826ee2e5d0fda0f783e041c25872add204e061c02ebfcd6f320`。前一次普通 `git apply` 继承 CRLF 转换，被哈希检查发现。重建后必须重新生成映射、已解析依赖清单，并使用新输出目录。

[15 秒演示](assets/gradle-demo.gif)是**剪辑后的转录渲染，不是现场录屏，也不是任务耗时**。实际缓存环境构建前后分别用时 82.59 秒、44.20 秒，属于单次观察。[转录与来源记录](assets/gradle-demo.provenance.json)注明源码、输入输出和边界。这个窄范围 CMake 样例不能证明任意工程自动修复、安装、JNI/设备行为、16 KB 运行、RELRO、商店验收或生产签名。

可用[反馈模板](feedback-template.md)提供脱敏命令、源码版本、输入来源/哈希、退出码/状态和第一个不清楚的步骤。
