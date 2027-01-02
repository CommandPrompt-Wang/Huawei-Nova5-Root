# 研究笔记

本目录按主题组织对华为 nova 5（SEA-AL00，Kirin 810，HarmonyOS 2.0.291）所做的 root 与 bootloader 研究。正文是整理后的结论及其依据；原始的实验记录和报告放在 `appendix/` 中，内容未经改写，其中的文件路径和图片引用指向研究时的原始位置。

## 正文

| 文件 | 内容 |
|---|---|
| [01-overview.md](01-overview.md) | 设备信息、研究目标与最终结果、研究过程概览、阅读顺序、重要注意事项 |
| [02-security-architecture.md](02-security-architecture.md) | 启动链与分区布局、镜像加密、eFuse、版本回滚限制、内核防护配置、HKIP 机制、无 root 时的信息泄漏与写入通道审计 |
| [03-com10-rescue.md](03-com10-rescue.md) | COM1.0 加载链：硬件条件、进入步骤、串口协议、head-resend 漏洞、加载流程，以及两次救砖实例（fastboot 分区写坏、EMUI 9.1 直刷失败） |
| [04-bootloader-unlock.md](04-bootloader-unlock.md) | 锁的两层结构、尝试过的全部解锁与降级路径（含 2026-12-31 EMUI 9.1 直刷失败的实测）、锁状态的存放位置、RSA 校验分析、永久解锁不可行的原因 |
| [05-kernel-exploit.md](05-kernel-exploit.md) | CVE-2023-6241 的原理、本机利用链、HKIP 的绕过方法、关键偏移、成功率与注意事项 |
| [06-kernelsu-late-load.md](06-kernelsu-late-load.md) | SukiSU-Nova 在 4.14 上的适配、模块签名绕过、一步式加载流程、`su` 的修复、稳定性问题、当前 root 的能力边界 |
| [07-lessons-and-references.md](07-lessons-and-references.md) | 经实测验证的经验教训、参考资料、仓库产物索引 |
| [08-selinux-policy-edit.md](08-selinux-policy-edit.md) | SELinux 策略编辑：路线 1（COW 策略编辑）与路线 3（sucompat 接管 `setenforce` 并控制路线 1 的 permissive 状态）、`u:r:ksu:s0` 域、交互式 `su` 的 fd wrapper 修复、模块启用验证（Zygisk Next 可用，LSPosed 不可行） |
| [09-vector-adaptation.md](09-vector-adaptation.md) | Vector 在 HarmonyOS 上的适配：跳过 system_server 注入、app 进程直连 daemon、新增的 SELinux 规则、Windows 构建修正、测试结果与管理器现状 |
| [10-future-work-2027.md](10-future-work-2027.md) | 未来（可能）的工作：不拆机前提下的工程机 9.1 离线准备（内核源码、SukiSU/RKSU 内核、引导链校验测试镜像、回滚判定），以及零售机的 Maple 适配 |

## 原始记录

| 文件 | 内容 |
|---|---|
| [appendix/2026-11-13-feasibility-conclusion.md](appendix/2026-11-13-feasibility-conclusion.md) | 无 root 时期的提权可行性评估，包含 GhostLock 方案的分析、内核防护矩阵和 `rt_mutex` 结构布局 |
| [appendix/2026-11-13-fastboot-static-analysis.md](appendix/2026-11-13-fastboot-static-analysis.md) | 零售 FASTBOOT 镜像的静态分析报告，确认正文已加密 |
| [appendix/CVE-2023-6241-ANALYSIS-raw.md](appendix/CVE-2023-6241-ANALYSIS-raw.md) | CVE-2023-6241 的源码核对和逐轮实验记录。由大肥鱼（AI）撰写，可读性不高，保留原文未整理，仅作细节查证用。 |
| [appendix/2026-12-24-to-26-work-log.md](appendix/2026-12-24-to-26-work-log.md) | COM1.0、fastboot 分区恢复、root 和 SukiSU 适配过程的工作日志 |
| [appendix/2026-12-26-to-27-route1-selinux-work-log.md](appendix/2026-12-26-to-27-route1-selinux-work-log.md) | 路线 1 SELinux 策略编辑与 LSPosed 排查的工作日志，含 avtab 哈希、prmem 只读、CFI 三处问题的定位过程 |
| [appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md](appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md) | EMUI 9.1 直刷失败（黑屏、无 eRecovery/fastboot）与 COM1.0 + 完整 2.0.291 回刷恢复的记录；含电池与连接干扰、HUT 流程核对、恢复后重新提权与动态管理器 |
| [appendix/2027-01-01-kirin-loader-unlock-analysis.md](appendix/2027-01-01-kirin-loader-unlock-analysis.md) | Kirin 710/810/970 fastboot loader 对比：710 的原厂解锁处理器与被打桩的 `isec_userlock_check`、810 缺少解锁处理器、nvme `FBLOCK` 更正与 `USRKEY` 写回实验 |
| [appendix/2027-01-01-eng91-readonly-recon.md](appendix/2027-01-01-eng91-readonly-recon.md) | 工程机 9.1.1.110 只读侦察：`libBootloaderOeminfo` 与 oeminfo 0x5f、TEE 客户端/TA 初步枚举、810 xloader 明文（Thumb-2）的 "sec verify" 路径分析 |
| [appendix/2027-01-01-emui91-jitbreak-recon.md](appendix/2027-01-01-emui91-jitbreak-recon.md) | EMUI 9.1（4.9.154）上的 JITBreak 可行性只读侦察：设备配置要点、9.1 内核源码与 Mali r16p0 的 CVE-2023-6241 代码核对、与 4.14.116 profile 的差异待办 |
| [appendix/2027-01-02-emui91-jitbreak-validation.md](appendix/2027-01-02-emui91-jitbreak-validation.md) | EMUI 9.1 JITBreak 设备验证走通（物理 R/W、cred/root、SELinux bypass、add_key）；KernelSU 三条路线判定不可行（ksymtab 清空 + rodata 保护 / 华为签名校验 / hkip debugfs 沙箱）；fastboot 命令面、RAM 扫描、bootloader 日志分析 |

## 参考资料存档

文章类参考资料的离线存档（HTML 与 Markdown，含图片）见 [../archived/README.md](../archived/README.md)。
