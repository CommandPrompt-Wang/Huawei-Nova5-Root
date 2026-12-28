# Vector 在本机上的适配

Vector（<https://github.com/JingMatrix/Vector>）是一个兼容 Xposed 模块的应用 hook 框架。本文说明它在华为 nova 5（SEA-AL00，HarmonyOS 2.0.291，Android 10）上的适配方案与验证结果：app 进程中的 Xposed 模块可以正常加载并 hook，system_server 保持原样。适配已作为 fork 仓库公开：<https://github.com/CommandPrompt-Wang/Vector>（`harmonyos` 分支），release 与可下载产物在 <https://github.com/CommandPrompt-Wang/Vector/releases/tag/harmonyos-v1.0>；源码补丁与构建产物也保存在本仓库的 `root/vector/` 下。

## 背景

HarmonyOS 的 system_server 由 mygote 启动，运行时是 Maple（`libmaplecore-all.so` 与 `libandroidmpl-rt.so`），而主 zygote 与 app 进程使用 ART（`libart.so`）。此前对 LSPosed 的排查（见 [08-selinux-policy-edit.md](08-selinux-policy-edit.md)）已经确认：Maple 在 system_server 中用 `InMemoryDexClassLoader` 加载框架 dex 会得到 `InMemoryDexFile[cookie=null]` 并抛出 `ClassNotFoundException`；LSPlant 与 Xposed 依赖的 ART `ArtMethod` 结构在 Maple 中没有对应实现；LSPosed 2.2.3 还曾在 system_server 的 `DexFile.finalize` 阶段触发 SIGSEGV。因此本机适配的目标是 app 进程的 hook，system_server 不做注入。

Vector 的原始设计依赖 system_server 侧的注入：app 进程通过 `activity` 服务上的专用事务向 system_server 请求框架服务 binder，由注入到 system_server 的 `BridgeService` 转交 daemon。跳过 system_server 注入后这条路径不可用，必须为 app 进程提供另一条获取框架服务的通道。

## 适配方案

### system_server 不注入

zygisk 模块的 `preServerSpecialize` 不再把 system_server 标记为注入目标，`postServerSpecialize` 直接返回并允许卸载模块库。system_server 进程完全不被修改，其运行时与行为都与未 root 时一致。

### app 进程直连 daemon

daemon 新增 `AppBridgeService`（`daemon/src/main/kotlin/org/matrix/vector/daemon/ipc/AppBridgeService.kt`），注册为服务 `vector_app`。app 进程的 zygisk 模块（`zygisk/src/main/cpp/ipc_bridge.cpp` 的 `RequestAppBinder`）优先查找 `vector_app`，用事务码 `'_VAP'` 发送进程名与心跳 binder；daemon 以 `Binder.getCallingUid()`/`getCallingPid()` 确认调用者身份，复用 `ManagerService.tryRegisterManagerProcess`、`ConfigCache.shouldSkipProcess` 与 `FrameworkService.registerHeartBeat` 完成注册，返回框架服务 binder。查找 `vector_app` 失败时回退到原始的 `activity` 路径，因此同一份源码在 system_server 可以注入的设备上仍走原设计。

### SELinux 规则

内核的 `handle_sepolicy()` 是返回 `-ENOSYS` 的 stub，模块自带的 `sepolicy.rule` 不会生效，所以 Vector 需要的规则写入 `root/kernel/patch-4.14/rules414.c`：

- 新增类型 `xposed_file` 与 `xposed_data`（`file_type`，带 `mlstrustedobject` 属性）；
- `allow appdomain default_android_service service_manager find`，使 `untrusted_app`、`platform_app`、`priv_app` 等普通应用域能查找 `vector_app`（`system_app` 与 `shell` 在基础策略中已有该权限）；
- Vector `sepolicy.rule` 的其余规则：`dex2oat` 对 `dex2oat_exec` 与 `system_linker_exec` 的 `execute_no_trans`；`dex2oat`、`installd`、`isolated_app`、`shell` 对 `xposed_file` 的访问；`shell` 对自身目录的写权限；`dex2oat` 对 `unlabeled` 与 `tmpfs` 的访问；`zygote` 到 `dex2oat` 的 Unix socket；所有域对 `xposed_data` 的访问；`system_server` 对 `default_android_service` 的查找。

这些规则包含在完整模块 `kernelsu_signed_selinux.ko` 与策略编辑模块 `kernelsu_signed_selinux_policy.ko` 中（见 [08-selinux-policy-edit.md](08-selinux-policy-edit.md)）。

### 管理器包列表的 Binder 修复

管理器通过 `IManagerService.getInstalledPackagesFromAllUsers` 获取软件包列表，返回值是 RikkaX 的 `ParcelableListSlice`：列表分片写入 Binder 回复，第一片随外层回复返回，其余通过回调 binder 逐片拉取。

管理器以三种方式并发调用这个接口（在线仓库的版本比对、模块扫描、应用列表），每次调用都在管理器 1 MiB 的 Binder 缓冲区中占有一份大回复；原实现每片 64 KiB，一次回复加 Binder 开销约 68.7 KiB。并发时缓冲区接近耗尽并碎片化，内核日志出现 `binder_alloc_buf size ... failed, no address space`（-ENOSPC），读取方表现为回调事务 `DeadObjectException`（"Transaction failed on small parcel"）。daemon 进程不受影响，SELinux 也没有相关拒绝记录，因此该失败与权限无关。

修复分两部分：把 `ParcelableListSlice`（MIT 许可，许可证副本在 `services/manager-service/LICENSE-RikkaX.txt`）连同其 AIDL 声明放进 `services/manager-service`，分片大小从 64 KiB 降到 32 KiB；管理器的 `DaemonClient.getInstalledPackagesFromAllUsers` 用 `Mutex` 串行执行，任何时刻最多只有一份大回复占用缓冲区。修复后管理器的模块列表与作用域编辑在 SELinux Enforcing 下正常工作。

## 安装与验证

设备上需要可用的临时 root 与 Zygisk Next（模块 id `zygisksu`）。安装顺序：加载完整模块 `kernelsu_signed_selinux.ko`，安装 Vector 模块 zip 与管理器，启用模块并配置作用域，然后执行 `ksud soft-reboot`。具体命令见 [../root/vector/README.md](../root/vector/README.md)。

验证用的最小 legacy Xposed 模块在 `root/vector/vectortest/`（包名 `com.example.vectortest`）。将其作用域设为 `com.android.settings` 与 `bin.mt.plus` 后：

- 设置（进程域 `u:r:system_app:s0`）中记录 `handleLoadPackage`，且 `Activity.onResume` hook 生效；
- MT 管理器（进程域 `u:r:untrusted_app_27:s0`）中记录 `handleLoadPackage`。

两个进程都运行在 ART 上，`InMemoryDexClassLoader` 与 LSPlant hook 工作正常。管理器的模块列表可以读取全部 248 个软件包并显示模块条目，作用域页面可以列出并勾选目标应用。

软重启不会结束旧的 `vectord` 进程（daemon 以文件锁保证单实例），更新模块后需要结束旧 `vectord` 并重新执行 `/data/adb/modules/zygisk_vector/service.sh`，或做一次真实重启。legacy 模块的清单需要声明 `xposedminversion` 元数据，否则框架仍会加载它，但管理器的模块列表不会显示。

## 注意事项与限制

- system_server 不注入：需要 hook 系统框架的 Xposed 模块不可用，管理器显示"系统框架 未注入"。这是 Maple 兼容性限制，与 SELinux 和 root 无关。进一步验证：Maple 的 `InMemoryDexClassLoader` 返回 `InMemoryDexFile[cookie=null]`；文件式 `BaseDexClassLoader`/`DexFile.loadDex` 即使把优化目录改成 system_server 所有、临时卸载 dex2oat 包装并在 permissive 下运行，对框架 dex 和 `/system/framework/am.jar` 仍以 `IOException` 失败。daemon 用 stock dex2oat 把框架 dex 预编译到 `DexPathList` 期望的 `oat/vector.dex`/`vector.vdex`（空上下文与 boot 上下文都试过）后，system_server 的 `DexFile.loadDex` 与 `BaseDexClassLoader` 仍拒绝该 oat，`DexPathList` 只能回退到 zip。当前 Maple 的 system_server 不能加载外部 dex/oat；要注入只能把框架 dex 放进系统类路径/系统镜像，或让 system_server 改用 ART，两者都涉及 init/ramdisk/mygote，不在本适配范围内。app 进程注入不受影响。
- 模块的 `sepolicy.rule` 不会生效：新增 SELinux 类型或规则必须修改 `rules414.c`、重新构建并签名内核模块后重新加载。
- 管理器与 daemon 必须一起更新：分片实现改动后只更新一侧，两端的分片协议会不一致。
- Vector 安装脚本在 `ro.maple.enable=1` 时向模块 `system.prop` 追加 `ro.maple.enable=0`。该属性变为 0 后 system_server 仍运行 Maple，即它不改变 system_server 的运行时选择。不要改动 `persist.mygote.*`、mygote 或 ramdisk 配置作为适配手段（原因见 [08-selinux-policy-edit.md](08-selinux-policy-edit.md) 的注意事项；2026-12-27 实测：设置 `persist.mygote.ss.disable=1` / `persist.mygote.disable=1` 后软重启进入数据恢复模式，选择关机后 bootloop，按键进 recovery 多次工厂级重置 + 清 cache 才恢复；system_server 是否真的切到 ART 无法观察）。
- 在 Windows 上构建需要纯 ASCII 源码路径、JDK 21、CMake 3.31.6、Ninja 1.12.1 与 NDK 30，且三个 CMake 字符串宏已在补丁中改为源码内硬编码；构建步骤见 [../root/vector/README.md](../root/vector/README.md)。
