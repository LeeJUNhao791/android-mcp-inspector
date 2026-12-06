# 复现受控真实 Gradle 样例

[English](README.md)

这是**受控真实 Gradle 样例**：新增的 CMake 配置刻意覆盖 NDK r28 默认值，使用 4 KB 来验证修复闭环。不是原样公共应用的缺陷；WebRTC 150 在此例本来合规，未被修复。

辅助脚本复用 `android-delivery-workflows/examples/android-app`，加入固定版本的公开 Android hello-jni 样例，构建实际 debug APK/AAB。不分发 APK/AAB/AAR/SO/JAR、密钥或构建产物。脚本属于本仓库 MIT 许可的文档复现支持，不是新增的服务端工具；下载的上游源码及 Apache-2.0 许可保持不变。

固定工作流提交为 `9d22eb6f8911b0f0fdc627086c5de40c3e63c0dd`。实测环境：Python 3.11、JDK 17.0.12、Gradle 8.13、AGP 8.13.1、Kotlin 2.2.10、SDK 35、NDK 28.2.13676358、CMake 3.22.1。新增 JNI 目标只包含 arm64-v8a；保留原应用及 WebRTC `io.github.webrtc-sdk:android:150.7871.01` 依赖，保持正常 AGP 符号 strip。

## 准备与构建

接着[五分钟指南](../five-minute-guide.zh-CN.md)的父目录继续，沿用 `$pageguardPython`。使用仓库外新的短工程和证据路径。将 `JAVA_HOME` 设置为 JDK 17，把 `$Sdk` 换成实际 SDK 位置。不要把 `$Case` 或 `$Patched` 指向用户工程。辅助脚本复制可信、干净且固定版本的工作流目录；请确认 `git status --porcelain` 没有输出。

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

`setup-gradle-case.py` 需要 Python 3.10+，下载 Android ndk-samples 提交 `485f2b9d19fddee10d67010a8f89a9c66d8e2734` 的三份源码/许可文件，并核对固定 SHA-256。保留下载的 Apache 许可和复制的工作流 MIT 许可。

```powershell
& $pageguardPython -B "$Inspector/docs/examples/setup-gradle-case.py" --workflow-repo $Workflow --destination $Case --android-sdk $Sdk
Push-Location -LiteralPath $Case
.\gradlew.bat --no-daemon --stacktrace --console=plain clean :app:assembleDebug :app:bundleDebug :app:exportDebugAarManifest
Pop-Location
```

原始验收因依赖已有缓存而使用 `--offline`；新环境先使用上面的联网构建。实际缓存构建前后分别为 82.59 秒、44.20 秒，是单次观察，不是性能承诺。

输出位于 `app/build/outputs/apk/debug/app-debug.apk`、`app/build/outputs/bundle/debug/app-debug.aab` 和 `app/build/reports/apk-16kb/resolved-aars.json`。依赖清单来自同次 Gradle 调用，记录实际解析的 WebRTC AAR。

## 审阅预览，仅在新副本应用并重建

`$Evidence` 在 `$Case` 之外，父目录已存在，每次使用新文件和输出路径。两个格式分别生成映射，因为 AAB 库条目带有 `base/` 前缀：

```powershell
& $pageguardPython -B "$Inspector/docs/examples/make-source-map.py" --project $Case --artifact "$Case/app/build/outputs/apk/debug/app-debug.apk" --output "$Evidence/apk-source-map.json"
& $pageguardPython -I -B "$Toolkit/skills/apk-page-size-check/scripts/pageguard.py" "$Case/app/build/outputs/apk/debug/app-debug.apk" --aar-manifest "$Case/app/build/reports/apk-16kb/resolved-aars.json" --source-map "$Evidence/apk-source-map.json" --output-dir "$Evidence/before-apk"
& $pageguardPython -B "$Inspector/docs/examples/make-source-map.py" --project $Case --artifact "$Case/app/build/outputs/bundle/debug/app-debug.aab" --output "$Evidence/aab-source-map.json"
& $pageguardPython -I -B "$Toolkit/skills/apk-page-size-check/scripts/pageguard.py" "$Case/app/build/outputs/bundle/debug/app-debug.aab" --aar-manifest "$Case/app/build/reports/apk-16kb/resolved-aars.json" --source-map "$Evidence/aab-source-map.json" --output-dir "$Evidence/before-aab"
```

预期基线退出 1/fail，有一个 `rebuild_owned_source` 补丁；WebRTC 按直接字节匹配，来源类型为 `maven`。如果只提供精确 AAR 候选、不提供已解析依赖清单，则为 `single_candidate`、来源类型 `unknown`。

保留基线输出。辅助脚本可在新的 `$Patched` 目录生成第二份相同的纯源码样例，避免复制构建缓存。先审阅 diff，再只给这份样例应用补丁。Windows 使用 `core.autocrlf=false`，构建前核对 CMake SHA 是否等于 `expected_after_sha256`：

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

按 `$Patched` 的实际产物重新生成映射，使用新路径复扫两个格式。预期退出 0/pass，不再生成补丁；不要给另一份构建复用旧映射和依赖清单。

```powershell
& $pageguardPython -B "$Inspector/docs/examples/make-source-map.py" --project $Patched --artifact "$Patched/app/build/outputs/apk/debug/app-debug.apk" --output "$Evidence/after-apk-source-map.json"
& $pageguardPython -I -B "$Toolkit/skills/apk-page-size-check/scripts/pageguard.py" "$Patched/app/build/outputs/apk/debug/app-debug.apk" --aar-manifest "$Patched/app/build/reports/apk-16kb/resolved-aars.json" --source-map "$Evidence/after-apk-source-map.json" --output-dir "$Evidence/after-apk"
& $pageguardPython -B "$Inspector/docs/examples/make-source-map.py" --project $Patched --artifact "$Patched/app/build/outputs/bundle/debug/app-debug.aab" --output "$Evidence/after-aab-source-map.json"
& $pageguardPython -I -B "$Toolkit/skills/apk-page-size-check/scripts/pageguard.py" "$Patched/app/build/outputs/bundle/debug/app-debug.aab" --aar-manifest "$Patched/app/build/reports/apk-16kb/resolved-aars.json" --source-map "$Evidence/after-aab-source-map.json" --output-dir "$Evidence/after-aab"
```

## 证据边界

CMake 故意只包含四条受支持命令，不证明任意 CMake 工程都能自动修复。源码映射是有本地字节核对的用户声明，不是认证的编译器来源或所有权。正常 strip 下，用 prestrip 的 `app/build/intermediates/cxx/.../obj/.../libhello-jni.so` 映射会得到 `needs_evidence` 且无补丁；改用实际 `stripped_native_libs` 输出才与打包字节相同并支持这个窄范围预览。

已检查 APK ELF 和 ZIP 对齐。AAB ELF 检查不能替代生成后的 APK ZIP 检查。独立验收还使用缓存的 bundletool 1.18.1 验证 after AAB，以标准 debug 签名生成 universal APK；该 APK 也通过静态 ELF/ZIP 检查。不宣称设备安装、16 KB 运行时、RELRO、商店验收、远程 issue 或生产签名。

## 公开源码来源

- 工作流基线：[android-delivery-workflows 固定提交](https://github.com/LeeJUNhao791/android-delivery-workflows/tree/9d22eb6f8911b0f0fdc627086c5de40c3e63c0dd/examples/android-app)，MIT；保留 `LICENSE-workflow`。
- Android NDK 样例：[ndk-samples 485f2b9](https://github.com/android/ndk-samples/tree/485f2b9d19fddee10d67010a8f89a9c66d8e2734/hello-jni)，Apache-2.0；脚本固定 `hello-jni.c`、`HelloJni.java`、上游 `LICENSE` 的 SHA-256，不匹配则停止。
- Maven 依赖：`io.github.webrtc-sdk:android:150.7871.01`，由原 Gradle 工程解析。这里不分发 AAR/APK/AAB、凭据、debug key 或构建产物。

受支持的四行 CMake 文件，before SHA-256 是 `c0c814e79ed77df682f7189ee607e8ab3c6b14ac162234347412d356dae03c06`；预期 after 是 `a8566f4e76359826ee2e5d0fda0f783e041c25872add204e061c02ebfcd6f320`。保留 UTF-8/LF。前一次 Windows 普通 `git apply` 继承了 `core.autocrlf` 并改变换行，after 哈希检查将其拒绝；上面的明确 `-c core.autocrlf=false` 命令已通过。
