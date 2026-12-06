# PageGuard 修复建议工具

[English](pageguard-planner.md) · [简体中文](pageguard-planner.zh-CN.md)

新增只读 MCP 工具 `plan_android_16kb_remediation`，调用显式配置的可信 Toolkit。原有检查工具的输入和返回契约保持兼容。v0.3.0 源码候选版及 CI 固定已验证的 [Toolkit `e8db80be81c7329c2228928a4d52c0df6da9a51e`](https://github.com/LeeJUNhao791/android-sdk-toolkit/commit/e8db80be81c7329c2228928a4d52c0df6da9a51e)，其中包含 `skills/apk-page-size-check/scripts/pageguard.py`；缺少规划工具的旧版本返回配置错误。

沿用现有固定 MCP 依赖环境，启动前把 `ANDROID_SDK_TOOLKIT_ROOT` 指向兼容 Toolkit。本次不增加运行依赖。工具不构建、下载、操作设备或创建远端 issue。

## 输入

```json
{
  "artifact_path": "/work/app.apk",
  "aars": ["/work/sdk.aar"],
  "aar_manifest": "/work/resolved-aars.json",
  "source_map": "/work/source-map.json"
}
```

仅 `artifact_path` 必填。客户端调用建议使用本地绝对路径，避免工作目录歧义。支持 APK/AAB，最多 100 个候选 AAR。依赖清单和源码映射格式见 [Toolkit 契约](https://github.com/LeeJUNhao791/android-sdk-toolkit/blob/main/docs/pageguard.md)。只检查自己拥有或获授权的输入。

## 返回及边界

返回 `exit_code`、完整 Toolkit `report` 和 `patch_previews`（每项为 `{path, diff}`）。工具在私有临时目录生成报告、读出补丁，并在返回前清理临时目录；不会永久保存报告或修改输入。若需保留文件包，请另行使用 Toolkit CLI 并选择新输出目录。

`pass=0`、`fail=1`、`invalid=2`、`not_applicable=3` 是正常检查结果，不是 MCP 调用错误。缺少或不兼容 Toolkit、补丁无法读取、规划超过 120 秒时返回工具错误。最多返回 100 份补丁，每份上限 256 KiB。报告和补丁可能有本地细节，分享或应用前需审阅。

原生库字节匹配只确定提供范围内的候选。多个候选保持歧义；Maven 坐标需要依赖清单支持。源码关联是显式本地证据，不是经认证的编译来源。AAB 静态结果不证明最终 APK ZIP 对齐、安装、JNI 行为或 16 KB 真机运行。补丁只是建议，应在副本应用、重新编译并复查。

## 本地验证

选择兼容 Toolkit 并安装固定 MCP 依赖后：

```sh
python -B -m unittest discover -s tests -p test_pageguard_stdio.py -v
```

测试使用明确标注的合成 APK/AAR 检查载体，不是可安装应用；覆盖真实 SDK stdio 调用、四种状态、依赖证据、补丁文本、输入未变及旧 Toolkit 错误。新鲜 JNI 构建和公开 AAR 扫描作为独立发布证据记录，不称作设备验收。
