# Vector 在本机上的适配

本文记录把 Vector（<https://github.com/JingMatrix/Vector>）适配到华为 nova 5（SEA-AL00，HarmonyOS 2.0.291，Android 10）的过程、改动和验证结果。结论是：system_server 仍然无法注入，但 app 进程的 Xposed 模块可以正常加载和执行 hook。适配以源码补丁的形式保存在 `root/vector/vector-harmonyos.patch`，对应的构建产物和测试模块也在 `root/vector/` 下。

## 背景

HarmonyOS 的 system_server 由 mygote 启动，运行时是 Maple（`libmaplecore-all.so` 和 `libandroidmpl-rt.so`），而不是主 zygote 和普通 app 进程使用的 ART（`libart.so`）。此前对 LSPosed 的排查已经确认了两点：Maple 在 system_server 中用 `InMemoryDexClassLoader` 加载框架 dex 会得到 `InMemoryDexFile[cookie=null]`，导致 `ClassNotFoundException`；LSPlant 和 Xposed 的 ART hook 依赖 ART 的 `ArtMethod` 结构，在 Maple 中没有对应的基础。LSPosed 2.2.3 还曾在 system_server 的 `DexFile.finalize` 中触发 SIGSEGV。因此，本机现实的目标是让 app 进程的 hook 工作，system_server 保持原样。

Vector 的原始架构里，app 进程拿不到框架服务 binder 就直接依赖 system_server。`IPCBridge::RequestAppBinder` 通过 `activity` binder 发送一个专用事务，system_server 中注入的 `BridgeService` 拦截这个事务，再调用 daemon 的 `attachProcess` 返回 `IFrameworkService`；daemon 则通过 `serial` 或 `serial_vector` 服务与 system_server 完成握手。跳过 system_server 注入以后，这条路径必然失败，实测也确实如此：app 进程的 `RequestAppBinder` 拿不到 binder，模块库被卸载，`handleLoadPackage` 不会执行。

Vector 的安装脚本会在 `ro.maple.enable` 为 1 时向模块的 `system.prop` 追加 `ro.maple.enable=0`。本机安装后该属性确实变成了 0，但 system_server 的 `/proc/<pid>/maps` 仍然包含 `libmaplecore-all.so` 和 `libandroidmpl-rt.so`，说明这个属性没有改变 system_server 的运行时选择。该属性由 Vector 自己添加，本次没有改动 `persist.mygote.*`、mygote 或 ramdisk 配置。

## 改动

### 跳过 system_server 注入

`zygisk/src/main/cpp/module.cpp` 的 `preServerSpecialize` 不再把 `should_inject_` 设为 true，而是设为 false 并记录一行日志。随后 `postServerSpecialize` 在入口处调用 `SetAllowUnload(true)` 返回，system_server 进程完全不被修改。app 进程的 `preAppSpecialize` 和 `postAppSpecialize` 路径保持不变。

### app 进程直接向 daemon 请求框架服务

daemon 新增 `daemon/src/main/kotlin/org/matrix/vector/daemon/ipc/AppBridgeService.kt`，在 `VectorDaemon.main` 中注册为服务 `vector_app`。这个服务的类型是 `default_android_service`，不会与系统已有的服务重名。它处理事务码 `'_VAP'`（0x5F564150）：读取进程名和心跳 binder，用 `Binder.getCallingUid()` 和 `Binder.getCallingPid()` 作为调用者身份，复用 `ManagerService.tryRegisterManagerProcess`、`ConfigCache.shouldSkipProcess` 和 `FrameworkService.registerHeartBeat`，最后返回 daemon 的 `FrameworkService` binder。

`zygisk/src/main/cpp/ipc_bridge.cpp` 的 `RequestAppBinder` 先尝试 `ServiceManager.getService("vector_app")`。找到后按新协议发送进程名和心跳，事务码为 `'_VAP'`；找不到时回退到原来的 `activity` 路径。这样同一份源码在 system_server 可以注入的设备上仍然走原路径，在本机上则走 daemon 直连路径。

### SELinux 规则

内核的 `handle_sepolicy()` 仍然是返回 `-ENOSYS` 的 stub，模块自带的 `sepolicy.rule` 不会被应用，所以 Vector 需要的规则被加入路线 1 的 `root/kernel/patch-4.14/rules414.c`。新增的类型是 `xposed_file` 和 `xposed_data`（均为 `file_type` 并带 `mlstrustedobject` 属性）。规则包括：

- `allow appdomain default_android_service service_manager find`，让普通 app 域也能查找 `vector_app`。`system_app` 和 `shell` 在基础策略里本来就有这个权限，`untrusted_app`、`platform_app` 和 `priv_app` 需要这条规则。
- Vector `sepolicy.rule` 中的其余规则：`dex2oat` 对 `dex2oat_exec` 和 `system_linker_exec` 的 `execute_no_trans`；`dex2oat`、`installd`、`isolated_app`、`shell` 对 `xposed_file` 的访问；`shell` 对 `shell` 目录的写权限；`dex2oat` 对 `unlabeled` 和 `tmpfs` 的访问；`zygote` 到 `dex2oat` 的 Unix socket；所有 domain 对 `xposed_data` 的访问；以及 `system_server` 对 `default_android_service` 的查找。

完整模块因此重新构建并签名，当前文件是 `root/ksu/modsign/kernelsu_signed_selinux.ko`（5,515,698 字节，SHA256 `EA3A934547050B8313EB0446DEB08E6322101E6B2844EB7E60DF9320E3A37ECB`）。只包含策略编辑、不包含 `setenforce` 控制的模块是 `root/ksu/modsign/kernelsu_signed_selinux_policy.ko`（5,443,354 字节，SHA256 `0F65D059905C9A34EB45C0F6F5CFF7D17A1E2C6F27004FC0621BB4AEC48158B5`）。未签名的 `root/ksu/modsign/kernelsu_selinux.ko` 和 `kernelsu_selinux.sig.der` 也已更新为同一版本。

### 管理器 UI 的包列表回退

Vector 的管理器通过 `IManagerService.getInstalledPackagesFromAllUsers` 获取软件包列表，返回值是 `rikka.parcelablelist.ParcelableListSlice`。这个类型先写入前 64 KB 的数据，再返回一个回调 binder，由读取方拉取剩余分片。本机上读取方只收到 67 项（共 248 项）后就在回调事务中收到 `DeadObjectException`，事务消息是 “Transaction failed on small parcel; remote process probably died”。daemon 进程本身仍然存活，也没有对应的 SELinux 拒绝记录。

为了在 daemon 这条路径不可用时至少能显示列表，管理器的 `AppRepository` 和 `RepoRepository` 增加了回退：当 daemon 调用失败时，改用管理器自己进程的 `PackageManager.getInstalledPackages`。本机在软重启后，app zygote 仍持有已经退出的旧 system_server 的 PackageManager binder，因此这个本地回退也会抛出 `DeadSystemException`。这是软重启之后系统运行时的状态问题，与 Vector 的注入无关；用 CLI 管理模块不受影响。真实重启可以清除这个旧 binder，但临时 root 需要重新加载，加载后通常又要做一次软重启才能启用 Zygisk 模块，所以本机在当前流程下仍会看到这个现象。

### Windows 构建修正

Vector 的 Gradle 工程在 Windows 上需要几处修正才能构建。项目路径必须是纯 ASCII，否则 Android Gradle Plugin 会直接拒绝非 ASCII 路径；本次把源码放在 `D:\Project\Vector`。构建使用 JDK 21、CMake 3.31.6、Ninja 1.12.1、NDK 30.0.16248370 和 Gradle 9.9.3。CMake 的字符串宏（`VERSION_NAME`、`INJECTED_PACKAGE_NAME`、`MANAGER_PACKAGE_NAME`）在 Windows 的引号处理下会被去掉引号，编译器把它们当作标识符而报错，因此这三个值改为在 `native/include/common/config.h` 和 `zygisk/src/main/cpp/module.cpp` 中硬编码，并从 `build.gradle.kts` 中移除对应的 `-D` 参数；`INJECTED_PACKAGE_UID` 仍然通过 `-D` 传入。

补丁相对于 Vector 上游的 `7afa2b8`（`Update dependencies and rebase LSPlant (#1111)`）生成，对应本地提交 `f4069ba`。补丁文件是 `root/vector/vector-harmonyos.patch`；构建产物是 `root/vector/Vector-vcanary-3120-1-Release.zip`（包含模块、daemon、管理器和框架）以及同一版本的 `root/vector/manager.apk`。管理器是用调试密钥签名的，安装时需要 `adb install -t`。

## 设备上的步骤与验证

设备上使用的 Zygisk Next 是 `1.5.3-880-22a1bf5-release`（模块 id 为 `zygisksu`），Vector 模块 id 为 `zygisk_vector`，管理器包名是 `org.matrix.vector.manager`。操作顺序是：先通过 `get-root.ps1` 加载合并内核模块，再把 Zygisk Next 和 Vector 模块安装到 `/data/adb/modules`，安装管理器，最后执行 `ksud soft-reboot`。Vector 模块的 `customize.sh` 会从 zip 中提取 32 位和 64 位的 `libzygisk.so`，所以构建时必须保留 `armeabi-v7a` 和 `arm64-v8a` 两个 ABI。

测试模块是一个最小的 legacy Xposed 模块，包名 `com.example.vectortest`，`assets/xposed_init` 指向 `com.example.vectortest.Hook`。它的源码和构建好的 APK 在 `root/vector/vectortest/`。在 CLI 中执行 `modules enable com.example.vectortest` 和 `scope add com.example.vectortest com.android.settings/0`、`scope add com.example.vectortest bin.mt.plus/0` 后，日志中出现：

- `VECTOR_TEST: handleLoadPackage com.android.settings`，随后是 `VECTOR_TEST: Activity.onResume hooked in settings`；
- `VECTOR_TEST: handleLoadPackage bin.mt.plus`。

`com.android.settings` 的进程域是 `u:r:system_app:s0`，`bin.mt.plus` 的进程域是 `u:r:untrusted_app_27:s0`，两者都在 app 进程的 ART 下运行。`InMemoryDexClassLoader` 和 LSPlant hook 在 app 进程中工作正常。管理器的“系统状态”页面可以显示版本、libxposed API 版本、SELinux 策略已加载和“系统框架 未注入”；“模块”页面因为上面提到的 `ParcelableListSlice` 和软重启后的 PackageManager 状态问题无法列出模块，暂时通过 `/data/adb/modules/zygisk_vector/cli` 管理模块和 scope。

软重启还有一个需要注意的行为：daemon 使用文件锁保证单实例，软重启不会结束旧的 `vectord` 进程，新模块里的 daemon 会因拿不到锁而退出。更新 Vector 模块后，需要结束旧的 `vectord` 并重新执行 `/data/adb/modules/zygisk_vector/service.sh`，或者做一次真实重启，才能让新 daemon 生效。本次调试中曾通过 `setprop ctl.restart zygote` 重启 app zygote，这个操作在本机上也重启了 system_server，daemon 会检测到 system_server 退出并重试握手，但 `vector_app` 服务仍然存在，app 注入不受影响。

## 限制

- system_server 不注入，因此需要 hook 系统框架的 Xposed 模块不可用。管理器会显示“系统框架 未注入”，这是 Maple 兼容性造成的，不是 SELinux 或 root 权限问题。
- 模块的 `sepolicy.rule` 仍然不会生效。以后如果需要新的 SELinux 类型或规则，必须修改 `rules414.c`、重新构建并签名内核模块，然后重新加载。
- 管理器的模块列表页在本机当前流程下不可用，CLI 可用；管理器本身的状态页、日志和在线仓库页面可以打开。
- 不要把 `persist.mygote.*`、mygote 或 ramdisk 配置当作适配手段。此前的 `persist.mygote.ss.disable=1` 曾导致 bootloop 和恢复出厂；Vector 自己追加的 `ro.maple.enable=0` 是它安装脚本的行为，本次没有改它，也没有改其他 mygote 配置。
