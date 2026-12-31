# root/ — 临时 root 方案

本目录包含在 SEA-AL00（Kirin 810，内核 4.14.116，HarmonyOS 2.0.291）上获得临时 root 所需的全部文件。方案由两部分组成：`cl_root` 利用 CVE-2023-6241 获得任意物理读写和 root 凭据，并在同一次运行中把签名后的 SukiSU-Nova 模块装入运行中的内核；模块随后通过 sucompat 为管理器和 `adb shell` 提供 `su`。默认使用的是完整模块 `kernelsu_signed_selinux.ko`（包含 SELinux 策略编辑、`setenforce` 控制与 Vector 适配规则）；基础模块 `kernelsu_signed.ko` 和不含 `setenforce` 控制的策略编辑模块 `kernelsu_signed_selinux_policy.ko` 也保留。技术细节见 [notes/05-kernel-exploit.md](../notes/05-kernel-exploit.md)、[notes/06-kernelsu-late-load.md](../notes/06-kernelsu-late-load.md) 与 [notes/08-selinux-policy-edit.md](../notes/08-selinux-policy-edit.md)。

模块不写入任何分区，重启后消失；`/data/adb/ksud` 与允许列表在普通重启后保留，只有恢复出厂设置才会丢失。

## 文件说明

| 路径 | 内容 |
|---|---|
| `exploit/cl_root.c`、`exploit/cl_root` | 提权 exploit 的源码和 aarch64 可执行文件（35,560 字节，SHA256 `14F26F47B48BBF628C5AF82F59D8EFAE8148D820D76924B39C61A45E1968839B`）。在同一次运行中完成提权、向内核密钥环添加证书、以 `allow_shell=1` 加载模块，最后调用 `setresuid` 获得带 HKIP 许可的 root；进入 su daemon 前清零窗口 PTE。app 侧使用同一份 `cl_root.c`，通过 `-DJITBREAK_APP` 启用 app 专属的 seccomp/task 分支；adb 侧不定义该宏。 |
| `exploit/deploy_ksu3.ps1` | 循环执行 exploit，直到 `/proc/modules` 中 `kernelsu` 达到 `Live`。每轮最长等待 100 秒，默认最多 10 轮。 |
| `exploit/run_sf.ps1` | 单次执行 exploit 并轮询日志的脚本，`deploy_ksu3.ps1` 调用它。只检查模块是否加载，不运行 `xqsu`。 |
| `exploit/xqsu.c`、`exploit/xqsu` | 早期使用的 su 客户端，连接 exploit 进程内的 su 守护进程。模块加载后不要再使用，原因见"注意事项"。 |
| `ksu/modsign/` | 完整模块 `kernelsu_signed_selinux.ko`（5,515,698 字节，SHA256 `EA3A934547050B8313EB0446DEB08E6322101E6B2844EB7E60DF9320E3A37ECB`，包含 SELinux COW 策略编辑、`setenforce` 控制、fd wrapper 修复与 Vector 适配所需的 SELinux 规则，见 [../notes/08-selinux-policy-edit.md](../notes/08-selinux-policy-edit.md) 与 [../notes/09-vector-adaptation.md](../notes/09-vector-adaptation.md)）、只包含 SELinux 策略编辑（不含 `setenforce` 控制）的 `kernelsu_signed_selinux_policy.ko`（5,443,354 字节，SHA256 `0F65D059905C9A34EB45C0F6F5CFF7D17A1E2C6F27004FC0621BB4AEC48158B5`）、基础模块 `kernelsu_signed.ko`（5,360,850 字节，SHA256 `1EB20B15F14FB95D19C75F182E2506CDC0D230CE6950FE147135DEBF3061AD30`）、未签名的 `kernelsu_selinux.ko`、`kernelsu_selinux_policy.ko`，以及签名证书 `cert.der`、`cert.pem` 和签名 `kernelsu_base.sig.der`、`kernelsu_selinux.sig.der`、`kernelsu_selinux_policy.sig.der`；私钥 `key.pem` 不随仓库。 |
| `ksu/ksud-aarch64` | SukiSU-Nova main（`4d2be92`）构建的 ksud（uapi 7，6,455,824 字节，SHA256 `18BB7AFFB58797C7D8EA12B8CABC2CE12E7C8D108FD6B744E3E1AB236FD0E5AE`），与内核模块 35204-7 的 UAPI 匹配，设备上位于 `/data/adb/ksud`。 |
| `ksu/scripts/` | 适配 4.14 内核时使用的调试和补丁脚本。 |
| `ksu/tests/` | 适配过程中的测试程序：`hello.ko` 及其加载器 `keyadd`、`ksu_fdtest`、`sucheck`、`sudirect` 等。 |
| `kernel/` | SukiSU 源码压缩包和 4.14 适配代码；内核源码 tar 不随仓库，见 [kernel/README.md](kernel/README.md)。 |
| `vector/` | Vector 适配产物：源码补丁、模块 zip、管理器和测试模块，见 [vector/README.md](vector/README.md) 与 [../notes/09-vector-adaptation.md](../notes/09-vector-adaptation.md)。 |
| `manager/manager_base.apk` | SukiSU-Nova 官方 v3.0.0（35000-6）管理器 APK 的备份；它自带的 `ksud` 是 uapi 6，与本内核（35204-7）不匹配。 |
| `manager/SukiSU_Nova_v3.0.0_35199-release.apk` | JITBreak 特供版管理器（v3.0.0 / 35199，JITBreak 签名，内置 uapi 7 的 `ksud`），与本内核匹配，是默认推荐安装的管理器。 |
| `state/allowlist.bin` | 设备上 `/data/adb/ksu/.allowlist` 的备份，其中包含 `com.android.shell`。 |
| `screenshots/` | 管理器显示"越狱模式"的截图。 |
| `logs/` | 成功加载模块时的 exploit 运行日志。 |
| `archive/` | 早期的两阶段加载脚本。 |

## 恢复 root

设备重启后，在仓库根目录运行：

```powershell
.\get-root.ps1 -Serial <your-device-serial>
```

`<your-device-serial>` 换成 `adb devices` 第一列；仓库中的设备序列号已脱敏。脚本默认推送完整模块 `root/ksu/modsign/kernelsu_signed_selinux.ko`，也可以用 `-Module` 指定其他模块（例如基础模块 `root\ksu\modsign\kernelsu_signed.ko` 或策略编辑模块 `root\ksu\modsign\kernelsu_signed_selinux_policy.ko`）。脚本推送 exploit、模块和证书，循环执行 exploit，实时输出完整日志，直到 `/proc/modules` 中 `kernelsu` 达到 `Live`，随后验证 `su -c id`、`allow_shell` 和 ksud。也可以手动完成：

```powershell
adb push root\exploit\cl_root /data/local/tmp/cl_root
adb push root\ksu\modsign\kernelsu_signed_selinux.ko /data/local/tmp/kernelsu_signed.ko
adb push root\ksu\modsign\cert.der /data/local/tmp/cert.der
adb shell chmod 755 /data/local/tmp/cl_root
.\root\exploit\deploy_ksu3.ps1 -Serial <your-device-serial> -MaxRounds 12
adb shell 'su -c id'
```

两点说明：

- exploit 单次运行的成功率高（2026-12-26 连续 5 次全新启动测试均一次通过），失败时设备可能重启，脚本会在设备重新上线后继续尝试。
- 模块刚加载时，`/proc/modules` 中的状态先显示为 `Loading`；此时 `finit_module` 尚未返回，sucompat 未就绪，`su` 会报 `inaccessible or not found`。验证前要等状态变为 `Live`（日志中出现 `finit_module ret=0`）。`get-root.ps1` 等待 `Live` 后再验证；若启动时模块已处于 `Loading`，则等待其变为 `Live`，不会重复加载。

## 注意事项

- **基础模块刷入后模块功能不可用；完整模块可用。** 基础 `kernelsu_signed.ko` 的 `su` 域为 `u:r:shell:s0`，SELinux 拒绝 `ctl.start`、`ctl.stop`，模块启用流程无法完成。改用 `kernelsu_signed_selinux.ko`（同一 exploit 加载）后 `su` 域为 `u:r:ksu:s0`，`ctl.start/ctl.stop` 可用，软重启（`ksud soft-reboot`）可完成，Zygisk Next 注入正常，交互式 `su` 和 `setenforce 0/1` 均正常工作；LSPosed 因 Maple runtime 兼容性不可用（与 SELinux/root 无关），见 [../notes/08-selinux-policy-edit.md](../notes/08-selinux-policy-edit.md)。Vector 的 app 进程注入已经可用，system_server 仍然不注入，见 [../notes/09-vector-adaptation.md](../notes/09-vector-adaptation.md)。
- **不要运行 `xqsu`，不要结束 `xqroot` 进程。** `xqsu` 是旧客户端，日常使用模块的 `su`；`cl_root` 在进入 su daemon 前会清零窗口 PTE，但 `xqroot` 的 GPU 上下文仍有悬空映射，结束它仍可能导致异常。
- **`/data/adb/ksud` 必须存在。** 内核的 sucompat 只有在该文件存在时，才把对 `/system/bin/su` 的执行重定向到 ksud；文件缺失时管理器显示"获取 Root 失败"。
- **恢复出厂后 `/data/adb/ksud` 与 `/data/adb/ksu/.allowlist` 会丢失**：用临时 su daemon 客户端（`/data/local/tmp/xqsu -c`，`get-root.ps1` 会推送）把 `root/ksu/ksud-aarch64` 放回 `/data/adb/ksud`（700）、`root/state/allowlist.bin` 放回 `/data/adb/ksu/.allowlist`（600）；记录见 [../notes/appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md](../notes/appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md)。
- 管理器如果在模块加载前已启动，界面不会显示"越狱模式"；强制停止并重新打开 `com.sukisu.nova` 即可刷新状态。
- SukiSU-Nova 官方管理器 v3.0.0（35000-6）自带的 `ksud` 是 uapi 6，本内核（35204-7）下刷写模块会报 `UAPI version mismatch: kernel=7, ksud=6`，官方版不能用于本内核。请使用 JITBreak 特供版管理器（fork <https://github.com/CommandPrompt-Wang/SukiSU-Nova> 的 `jitbreak` 分支，release <https://github.com/CommandPrompt-Wang/SukiSU-Nova/releases/tag/jitbreak-35199>，`SukiSU_Nova_v3.0.0_35199-release.apk`，35199，JITBreak 签名，内置 uapi 7 的 `ksud`）并注册为 dynamic manager，步骤见 [JITBreak README](https://github.com/CommandPrompt-Wang/JITBreak#管理器)。
- **动态管理器注册**只在内核内存中，重启 + 重新提权后需重做；未注册时 SukiSU 管理器显示"未安装"。本机命令：`su -c "/data/adb/ksud manager add com.sukisu.nova 835 9c537bc759003ca6fdeabcd507caf09ec4bd0c5bdbc9faa36eb747215aa21847"`，再 `su -c "/data/adb/ksud manager set-enabled true"`；JITBreak 应用 v0.1.4 会在提权成功后自动注册。
- 管理器显示的钩子类型"Tracepoint Syscall Redirect"是内核上报的默认值；4.14 上实际使用的是直接替换 `sys_call_table` 表项的方式。
- 基础模块的 `su` 域为 `u:r:shell:s0`，完整模块为 `u:r:ksu:s0`；SELinux 默认处于 Enforcing 状态，需要时可以用 `setenforce 0` 通过模块切换为 permissive，`setenforce 1` 恢复进入 permissive 之前的 permissive 集合。能力边界的详细列表见 [notes/06-kernelsu-late-load.md](../notes/06-kernelsu-late-load.md) 与 [notes/08-selinux-policy-edit.md](../notes/08-selinux-policy-edit.md)。
- `ksu/modsign/key.pem` 是模块签名私钥，请勿公开。
