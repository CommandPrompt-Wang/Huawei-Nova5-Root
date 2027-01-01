# 研究总览

## 研究对象

| 项目 | 内容 |
|---|---|
| 设备 | 华为 nova 5，型号 `SEA-AL00`，SoC 代号 `orlando` |
| SoC | Kirin 810 |
| 系统版本 | HarmonyOS 2.0.0.291（初始 `C00E230R1P3`；2026-12-31 回刷后为 `C00E230R6P3`），Android 10 / EMUI 12.0.0 框架 |
| 内核 | 4.14.116，clang 9.0.3 构建，2023-01-19 |
| adb 序列号 | `<device-serial>` |
| 初始状态 | bootloader 锁定（`bootlock=locked userlock=locked verifiedbootstate=green flash.locked=1`），eFuse 已熔断（`efuse_status=0`），无 root |

## 研究目标与最终结果

研究的最初目标是永久解锁 bootloader 并获得 root。最终达成的是临时 root 与一套可用的救砖方法；直接解锁 bootloader 的各种路径都不可行。最后一条"临时解锁 fastboot 加直刷旧固件"的组合方案于 2026-12-31 实测失败：刷完 EMUI 9.1 后设备黑屏、无 eRecovery/fastboot，随后通过 COM1.0 + 完整 2.0.291 包恢复。**降级法基本被否决**，详见 [04-bootloader-unlock.md](04-bootloader-unlock.md)。

| 项目 | 状态 | 说明 |
|---|---|---|
| 临时 root | 可用 | 利用 CVE-2023-6241（[Mali kbase JIT 竞态](https://securitylab.github.com/advisories/GHSL-2023-224_Arm_Mali/)）获得任意物理读写，再把 [SukiSU-Nova](https://github.com/SukiSU-Ultra/SukiSU-Nova) 的 `kernelsu.ko` late-load 进运行中的内核。重启后失效，需重新执行 exploit。`su` 域为 `u:r:ksu:s0`（COW 策略编辑，见 [08-selinux-policy-edit.md](08-selinux-policy-edit.md)）；模块启用已验证到 Zygisk Next 层，LSPosed 因 Maple runtime 兼容性不可用。 |
| COM1.0 / VCOM 加载链 | 可用（物理连接须可靠） | 通过测试点、三代工程线和 head-resend 漏洞，把 xloader、uce、fastboot 依次加载到 RAM，进入 board fastboot。熔断机上同样有效；2026-12-31 用它从 9.1 失败状态恢复 2.0.291。电池松动时上传全部 ACK 也不会有 fastboot。 |
| 临时 FB 解锁 | 可用，重启失效 | 在 RAM 中的 board fastboot 里 `FB LockState` 为 `UNLOCKED`，但 `USER Lock` 仍为 `LOCKED`。 |
| 永久解锁 bootloader | 不可行 | 直接解锁不可行（`oem unlock` 已移除、USER Lock 固定、FB Lock 依赖华为私钥）。最后的组合路径（临时解锁 fastboot → 直刷 EMUI 9.1）已于 2026-12-31 实测失败，见 [04-bootloader-unlock.md](04-bootloader-unlock.md)。 |
| 降级到 EMUI 9.1 | 已尝试，失败 | dload 强刷、[HiSuite Proxy](https://github.com/ProfessorJTJ/HiSuite-Proxy)、HiSuite 官方回滚三种方式都被 `vrl` 的版本下限拒绝；2026-12-31 用 COM1.0 临时 FB 解锁 + Full OTA 直刷（9.1 ptable、完整包、工程机 VRL 对）后设备黑屏、无 eRecovery/fastboot，失败原因未定位；随后回刷 2.0.291 恢复。 |
| 系统适配（LineageOS） | 未开展 | 内核可用华为开源的 4.14.116 源码，主要工作量在私有 HAL 与 GSI 的兼容性适配；没有原理障碍，未投入时间。 |
| 救砖 | 可用 | fastboot 分区写坏后可刷回 `UPDATE.APP` 中的 FASTBOOT 镜像；2026-12-31 的 9.1 失败状态通过 COM1.0 + 完整 2.0.291 包 + 原厂 VRL 对恢复（见 [03-com10-rescue.md](03-com10-rescue.md)）。物理连接要可靠，否则上传全部 ACK 也不会有 fastboot。 |

## 研究过程

| 时间 | 主要工作 | 结论 |
|---|---|---|
| 2026-11-13 | 在无 root 条件下评估提权可行性：审计内核防护配置、信息泄漏通道和写入通道；评估 GhostLock 利用方案；静态分析零售 FASTBOOT 镜像。 | 没有任何可用的泄漏或写入通道，GhostLock 方案缺少 waiter 栈地址而无法完成；零售 FASTBOOT 镜像正文已加密，无法离线分析其命令表。 |
| 2026-11 下旬至 12 月下旬 | 建立 COM1.0 / VCOM 加载链；测试 fastboot 中的 OEM 命令；尝试用 root 直接写分区、降级等多种方式解锁。 | 加载链可用；直接写 fastboot 分区导致无法开机，随后通过 COM1.0 恢复；所有解锁与降级尝试均被拒绝。 |
| 2026-12-24 | 把 CVE-2023-6241 的公开利用移植到本机的 Bifrost r18p0 JM 驱动，逐步建立任意物理读写并修改 cred。 | 首次获得 uid=0，但发现华为 HKIP 机制会在后续系统调用中杀掉"看起来是 root"的进程；经过多轮实验，最终通过让内核正常执行一次 `commit_creds` 绕过。 |
| 2026-12-25 | 把 [SukiSU-Nova](https://github.com/SukiSU-Ultra/SukiSU-Nova) 适配到 4.14.116 内核并 late-load。 | 绕过 `MODULE_SIG_FORCE` 和 HKIP 的 `.rodata` 保护，管理器显示"越狱模式"。 |
| 2026-12-26 | 修复 `adb shell` 下的 `su`；解决两处导致设备重启的稳定性问题；测量当前 root 的能力边界；dump 分区并分析 bootloader 的锁机制。 | root 在 `adb shell` 下可用；确认锁状态和密钥位于安全世界，Android 侧的 root 无法触及。 |
| 2026-12-26 至 12-27 | 在 4.14 模块中实现 SELinux 策略编辑（prmem 只读内存的 COW 方案），创建 `u:r:ksu:s0` 域并验证模块启用。 | `ctl.start/ctl.stop` 可用，Zygisk Next 注入正常；LSPosed 1.9.2/2.2.3 均在 system_server 加载框架 dex 时失败（Maple runtime 兼容性问题），与 SELinux/root 无关。见 [08-selinux-policy-edit.md](08-selinux-policy-edit.md)。 |
| 2026-12-31 | 先用同版本 2.0.291 全量预演验证恢复通道；随后通过 COM1.0 临时 FB 解锁 + Full OTA 直刷 EMUI 9.1（9.1 ptable、完整包、工程机 9.1 VRL 对）→ 黑屏、无 eRecovery/fastboot；最后用 COM1.0 + 完整 2.0.291 包 + 原厂 VRL 对回刷恢复，并重新提权。 | 降级法基本被否决（根因未定位）；恢复通道再次验证；关键前提是电池与连接可靠。详见 [appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md](appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md)。 |
| 2027-01-01 | 反汇编对比 Kirin 710 / 810 / 970 的 fastboot loader（Kirin-Tool 的明文 loader）；在工程机 9.1.1.110 上做 nvme 只读解析、`USRKEY` 写回实验与 `oem unlock` 测试。 | 810 的 loader 不含解锁处理器（`oem unlock` 只留在白名单，无 handler）；710 有华为原厂 `usr_fastboot_unlock`，但其 `isec_userlock_check` 被改成 `mov w0,#0; ret` 恒过；nvme 更正：工程机 `FBLOCK=0`、零售机 `1`，且 `USRKEY` 写入无效后已还原。详见 [appendix/2027-01-01-kirin-loader-unlock-analysis.md](appendix/2027-01-01-kirin-loader-unlock-analysis.md)。 |

## 阅读顺序

1. 本文：设备、目标与结论。
2. [02-security-architecture.md](02-security-architecture.md)：固件层和内核层的防护机制，是理解后续各篇"为什么走不通"的前提。
3. [03-com10-rescue.md](03-com10-rescue.md)：COM1.0 加载链的硬件要求、串口协议、加载流程，以及救砖实例（fastboot 分区写坏、9.1 降级失败）。
4. [04-bootloader-unlock.md](04-bootloader-unlock.md)：尝试过的全部解锁与降级路径（含 EMUI 9.1 直刷失败的实测）、锁状态的存放位置，以及降级法被否决后的结论。
5. [05-kernel-exploit.md](05-kernel-exploit.md)：CVE-2023-6241 的漏洞原理、本机利用链，以及绕过 HKIP 的方法。
6. [06-kernelsu-late-load.md](06-kernelsu-late-load.md)：SukiSU-Nova 的 4.14 适配、late-load 流程、稳定性注意事项和当前 root 的能力边界。
7. [07-lessons-and-references.md](07-lessons-and-references.md)：经验教训、参考资料和产物索引。

## 需要特别注意的事项

- 不要用 root 和 `dd` 直接向 `fastboot`、`vbmeta` 等受保护分区写入镜像。bootloader 会校验镜像签名，不匹配的镜像会导致设备无法开机。
- 模块加载后不要运行 `xqsu`，也不要结束 `xqroot` 进程。exploit 进程的页表带有损坏的 PTE，fork 或退出会触发内核 panic。
- 设备的 eFuse 已经熔断，不可逆。不要把系统降到 102.0.0.291 以下。
- 模块签名私钥 `root/ksu/modsign/key.pem` 和设备序列号等状态文件不应公开。
