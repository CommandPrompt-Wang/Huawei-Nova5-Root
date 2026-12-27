# Vector HarmonyOS 适配版（app 进程注入）

[English](#eng)

JingMatrix/Vector 的分支，为华为 nova 5（SEA-AL00，Kirin 810，HarmonyOS 2.0.291，Android 10，内核 4.14.116）做了适配：**Xposed 模块注入 app 进程**。system_server 在 HarmonyOS 上运行 Maple runtime，无法注入，保持原样；需要 hook 系统框架的模块不可用。

基于上游 `7afa2b8`，改动共三个提交：

1. **app 进程直连 daemon**。system_server 不再注入；daemon 注册 `vector_app` 服务，app 进程的 zygisk 模块直接向它请求框架服务 binder（事务码 `'_VAP'`），不再经过 system_server 里的 BridgeService。查找失败时回退到原始路径。
2. **管理器 Binder 分片修复**。包列表的 `ParcelableListSlice` 分片从 64 KiB 降到 32 KiB（随库内嵌，MIT 许可），管理器对 daemon 的包列表请求串行化——并发的大回复曾耗尽管理器 1 MiB 的 Binder 缓冲区（-ENOSPC）。
3. **daemon 包查询串行化**。大型 `PackageInfo` 回复与逐包组件查询并发时曾耗尽 daemon 的 Binder 缓冲区，现对实际的 binder 调用持锁。

## 安装

前提：设备已通过 [Huawei-Nova5-Root](https://github.com/CommandPrompt-Wang/Huawei-Nova5-Root) 的完整内核模块 `kernelsu_signed_selinux.ko` 获得临时 root（它内置本适配所需的 SELinux 规则 `xposed_file`/`xposed_data` 与 `appdomain → default_android_service find`；该内核的 `handle_sepolicy()` 是 stub，模块 zip 自带的 `sepolicy.rule` 不会生效），并已安装 Zygisk Next（验证使用 1.5.3-880）。

```powershell
# 1. 安装模块
adb push Vector-vcanary-3120-1-Release.zip /data/local/tmp/vector.zip
adb shell 'su -c "/data/adb/ksud module install /data/local/tmp/vector.zip"'

# 2. 安装管理器（调试密钥签名，需要 -t）
adb install -t manager.apk

# 3. 启用模块、配置作用域，然后软重启
adb shell 'su -c "/data/adb/modules/zygisk_vector/cli modules enable <模块包名>"'
adb shell 'su -c "/data/adb/modules/zygisk_vector/cli scope add <模块包名> <应用包名>/0"'
adb shell 'su -c "/data/adb/ksud soft-reboot"'
```

模块与作用域也可以用管理器的"模块"页管理。软重启不会结束旧的 daemon 进程；更新模块后需要结束旧 `vectord` 并执行 `/data/adb/modules/zygisk_vector/service.sh`，或做一次真实重启。

## 限制

- 仅在 SEA-AL00（HarmonyOS 2.0.291）上验证。其它设备需要等效的 SELinux 规则，否则普通应用域查找 `vector_app` 会被拒绝。
- system_server 不注入：依赖系统框架的 Xposed 模块不可用，管理器显示"系统框架 未注入"。
- legacy 模块需要在清单中声明 `xposedminversion` 元数据，否则框架仍会加载它，但管理器的模块列表不显示。

## 许可证

按上游 GPL-3.0 分发；内嵌的 RikkaX `ParcelableListSlice` 为 MIT 许可。源码改动见 `vector-harmonyos.patch` 与 `harmonyos` 分支的提交历史。

---

<div id="eng"></div>

# Vector HarmonyOS adaptation (app-process injection)

A fork of JingMatrix/Vector adapted for the Huawei nova 5 (SEA-AL00, Kirin 810, HarmonyOS 2.0.291, Android 10, kernel 4.14.116): **Xposed modules are injected into app processes**. system_server runs the Maple runtime on HarmonyOS and cannot be injected, so it is left untouched; modules that hook the system framework are unavailable.

Based on upstream `7afa2b8`, three commits:

1. **Apps reach the daemon directly.** system_server is no longer injected; the daemon registers a `vector_app` service, and the app-side zygisk module requests its framework-service binder from it directly (transaction code `'_VAP'`) instead of going through the in-system_server BridgeService. Falls back to the original path when the service is absent.
2. **Manager Binder slice fix.** The package list's `ParcelableListSlice` chunks shrink from 64 KiB to 32 KiB (library vendored, MIT), and the manager serialises its package-list requests — concurrent large replies used to exhaust the manager's 1 MiB Binder buffer (-ENOSPC).
3. **Daemon package queries serialised.** A large `PackageInfo` reply and per-package component checks used to overlap and exhaust the daemon's Binder buffer; the actual binder calls now hold one lock.

## Install

Prerequisites: temporary root through the complete kernel module `kernelsu_signed_selinux.ko` from [Huawei-Nova5-Root](https://github.com/CommandPrompt-Wang/Huawei-Nova5-Root) (it carries the SELinux rules this adaptation needs: `xposed_file`/`xposed_data` and `appdomain → default_android_service find`; `handle_sepolicy()` is a stub on that kernel, so the module zip's own `sepolicy.rule` never applies), and Zygisk Next (verified with 1.5.3-880).

```powershell
# 1. Install the module
adb push Vector-vcanary-3120-1-Release.zip /data/local/tmp/vector.zip
adb shell 'su -c "/data/adb/ksud module install /data/local/tmp/vector.zip"'

# 2. Install the manager (debug-signed, needs -t)
adb install -t manager.apk

# 3. Enable the module, set a scope, then soft reboot
adb shell 'su -c "/data/adb/modules/zygisk_vector/cli modules enable <module package>"'
adb shell 'su -c "/data/adb/modules/zygisk_vector/cli scope add <module package> <app package>/0"'
adb shell 'su -c "/data/adb/ksud soft-reboot"'
```

Modules and scopes can also be managed from the manager's Modules page. A soft reboot does not kill the old daemon process; after updating the module, kill the old `vectord` and run `/data/adb/modules/zygisk_vector/service.sh`, or reboot for real.

## Limitations

- Verified only on SEA-AL00 (HarmonyOS 2.0.291). On other devices the equivalent SELinux rules are required, or untrusted app domains cannot find `vector_app`.
- system_server is not injected: modules that hook the system framework are unavailable, and the manager shows "system framework not injected".
- A legacy module must declare the `xposedminversion` manifest metadata; the framework still loads it without that, but the manager's module list does not show it.

## License

Distributed under the upstream GPL-3.0; the vendored RikkaX `ParcelableListSlice` is MIT. The source changes are in `vector-harmonyos.patch` and the commit history of the `harmonyos` branch.
