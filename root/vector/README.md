# Vector 适配产物

本目录保存 Vector 在华为 nova 5（SEA-AL00，HarmonyOS 2.0.291）上的适配产物。完整的背景、改动说明、验证过程和限制见 [../../notes/09-vector-adaptation.md](../../notes/09-vector-adaptation.md)。

用户直接下载：<https://github.com/CommandPrompt-Wang/Vector/releases/tag/harmonyos-v1.0>（模块 zip、管理器 APK 与源码补丁，说明见 release 页）。

| 文件 | 说明 |
|---|---|
| `vector-harmonyos.patch` | 相对 Vector 上游 `7afa2b8` 的源码补丁，对应 fork `harmonyos` 分支的三个提交（`f4069ba`、`65400bc`、`9540d19`），包含 app 进程注入、daemon 直连、Binder 分片与包查询串行化修复 |
| `Vector-vcanary-3120-1-Release.zip` | 用该补丁构建的模块 zip，包含 `zygisk_vector` 模块、daemon、管理器、框架 dex 和 32/64 位 `libzygisk.so` |
| `manager.apk` | zip 中的管理器，调试密钥签名，安装时使用 `adb install -t` |
| `release-note-harmonyos.md` | fork release（<https://github.com/CommandPrompt-Wang/Vector/releases/tag/harmonyos-v1.0>）使用的双语发布说明 |
| `vectortest/` | 用于验证的最小 legacy Xposed 模块源码和构建好的 APK |
| `LICENSE` | Vector 的 GPL-3.0 许可证 |

## 安装

设备上需要已经有可用的临时 root 和 Zygisk Next（模块 id `zygisksu`；验证使用 `1.5.3-880-22a1bf5-release`）。先加载完整模块 `kernelsu_signed_selinux.ko`，然后依次执行：

```powershell
# 安装 Vector 模块
adb push root\vector\Vector-vcanary-3120-1-Release.zip /data/local/tmp/vector.zip
adb shell 'su -c "/data/adb/ksud module install /data/local/tmp/vector.zip"'

# 安装管理器（调试签名）
adb install -t -r root\vector\manager.apk

# 安装测试模块（可选）
adb install -r root\vector\vectortest\vectortest.apk

# 启用模块并做一次软重启
adb shell 'su -c "/data/adb/modules/zygisk_vector/cli modules enable com.example.vectortest"'
adb shell 'su -c "/data/adb/modules/zygisk_vector/cli scope add com.example.vectortest com.android.settings/0"'
adb shell 'su -c "/data/adb/ksud soft-reboot"'
```

模块管理使用 `/data/adb/modules/zygisk_vector/cli`，例如 `cli modules enable <包名>`、`cli scope add <模块包名> <应用包名>/<用户 id>`、`cli status`。管理器的模块列表页可以列出模块并编辑作用域；验证用的 legacy 模块需要声明 `xposedminversion` 元数据，详见笔记。

## 应用补丁并重新构建

补丁基于 Vector 上游提交 `7afa2b8`：

```bash
git clone https://github.com/JingMatrix/Vector.git
cd Vector
git checkout 7afa2b8
git submodule update --init --recursive
git am /path/to/vector-harmonyos.patch
```

构建需要 JDK 21、Android SDK（compileSdk 37.2）、NDK 30.0.16248370、CMake 3.28 以上（验证使用 3.31.6）和 Ninja 1.11 以上（验证使用 1.12.1）。源码路径必须是纯 ASCII，否则 Android Gradle Plugin 会拒绝构建。在 Windows 上把 CMake 的 `bin` 目录和 Ninja 所在目录放到 `PATH` 前面，设置 `JAVA_HOME` 和 `ANDROID_HOME` 后执行：

```powershell
.\gradlew.bat zipAll --console=plain
```

产物在 `zygisk/release/Vector-*-Release.zip`。补丁已经在源码中硬编码了 `VERSION_NAME`、`INJECTED_PACKAGE_NAME` 和 `MANAGER_PACKAGE_NAME`，因此 Windows 下不需要再处理这三个字符串宏的引号。

## 许可证

Vector 及其衍生补丁和构建产物按 GPL-3.0 分发；上游源码见 <https://github.com/JingMatrix/Vector>。本目录中的 `LICENSE` 是 Vector 的许可证副本。补丁包含 RikkaX 的 `ParcelableListSlice`（MIT 许可）的本地副本，许可证在 `services/manager-service/LICENSE-RikkaX.txt`。
