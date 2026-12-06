# First-use feedback / 首次使用反馈

Copy this into your own notes or a GitHub issue. This is an unfilled template, not collected user feedback. Keep customer apps, native binaries, signing keys, private paths and raw client conversations private. For an existing reproducible defect, the [bug report template](../.github/ISSUE_TEMPLATE/bug_report.md) is also available.

可复制到个人记录或 GitHub issue。这是待填写模板，不代表已获得外部用户反馈。客户应用、原生二进制、签名密钥、私人路径和原始客户端会话不要公开。已有可复现缺陷也可使用[缺陷模板](../.github/ISSUE_TEMPLATE/bug_report.md)。

```text
Goal / 想完成的任务:
Inspector + Toolkit commits / 两仓源码提交:
OS + Python + MCP client / 系统、Python、MCP 客户端:
Input origin + SHA-256 / 输入来源及哈希: synthetic / controlled Gradle / own authorized app
CLI command or tool arguments (sanitized) / 脱敏 CLI 命令或工具参数:
Exit code + report.status / 退出码及报告状态:
Library entry + ELF/ZIP/origin/remediation excerpt / 库条目及相关字段摘录:
Same-build AAR/source evidence available? / 有无同次 AAR/源码证据:
Expected / 预期:
Observed / 实际:
First confusing step / 第一个不清楚的步骤:
Time to first report (exclude prerequisites/builds) / 不含准备及构建的首份报告耗时:
Reproduces with new output directories? / 换新输出目录能否复现:
```

A static pass or a reviewed patch is not device/runtime/store acceptance. If reporting device behavior, identify it as separate observed evidence.

静态通过或补丁审阅不等于设备、运行时或商店验收。设备行为请另列实际观察证据。
