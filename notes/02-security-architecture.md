# 设备安全架构

本文描述 SEA-AL00 在固件层和内核层的防护机制。后续关于 bootloader 解锁和内核提权的结论都以这些事实为前提。

## 启动链与分区布局

设备使用 UFS 存储，GPT 中共有 78 个分区。xloader 不在 GPT 中，它存放在 UFS 的 boot LUN 上；因此 fastboot 分区写坏后仍可通过 COM1.0 恢复，而 xloader 损坏则是无法修复的硬砖。

与本研究相关的主要分区如下：

| 分区 | 大小 | 作用 |
|---|---|---|
| `xloader` | 204,800 B（镜像） | BootROM 之后的第一级加载器，位于 boot LUN |
| `bl2` | 4 MiB | 第二级 bootloader，包含 fastboot 的部分锁定逻辑 |
| `fastboot` | 12 MiB | fastboot 模式的主体 |
| `trustfirmware` / `teeos` | 2 MiB / 8 MiB | 安全世界固件（TEE） |
| `secure_storage` / `hisee_*` | 32 MiB 等 | 安全存储与 Hisee 安全核相关镜像 |
| `vrl` / `vrl_backup` | 各 0.5 MiB | 版本回滚限制（Version Rollback Limit） |
| `oeminfo` | 96 MiB | OEM 信息，包含大量状态项 |
| `nvme` | 5 MiB | 传统 NV 配置项 |
| `veritykey` / `vbmeta*` | 1 MiB / 4 MiB 等 | AVB 校验相关 |
| `boot` / `recovery` | 25 MiB / 45 MiB | 内核与 recovery |
| `super` | 5592 MiB | system、vendor、product 等逻辑分区，以 dm-verity 方式只读挂载 |

## 固件层防护

### 镜像加密与签名

xloader、bl2、fastboot、trustfirmware、teeos 等镜像都采用海思的 secure image 格式：每条记录由 0x80 字节的明文头（包含镜像名和 `reserved for dieid` 占位）、加密参数区和密文正文组成，并与芯片的 die ID 绑定。对零售 FASTBOOT 镜像的静态分析表明，正文每 4 KiB 的熵在 7.95 以上，不存在任何可识别的压缩或容器格式，解密和验签都在安全世界中完成。因此无法从固件包中读出 bootloader 的代码或命令表，这一点对 EMUI 9.1.1 的旧固件同样成立。

向 `fastboot`、`vbmeta` 等受保护分区写入镜像时，bootloader 会校验镜像签名。只有 `UPDATE.APP` 中提取出的、与设备匹配的原始镜像才能通过校验；用 `dd` 从分区读出的内容或其他来源的镜像都会被拒绝。`misc` 等不受保护的分区可以直接写入。

### eFuse 熔断

设备的 `/proc/cmdline` 中 `efuse_status=0`，表示 eFuse 已熔断。熔断带来的后果有三点：BootROM 的 USB 下载模式不再对普通短接响应，必须借助带 10k 电阻的工程线才能枚举 `HUAWEI USB COM 1.0`；熔断不可逆；曾推测把系统降到熔断之前的版本时，旧内核缺少与新 USB PHY 状态匹配的驱动，可能出现 USB 2.0、快充和 fastboot 连接失效——但本机 2026-12-31 的 EMUI 9.1 降级实测根本没有启动到可观察 USB 的阶段，这个推测未获验证。

### 版本回滚限制

`vrl` 分区记录了允许启动的最低版本。本机的下限是 102.0.0.291，dload 强刷 EMUI 9.1.1.185、[HiSuite Proxy](https://github.com/ProfessorJTJ/HiSuite-Proxy) 和 HiSuite 官方回滚三种方式都在这一检查处被拒绝。版本检查位于引导链的最底层，recovery 分区也不允许写入更旧的镜像。`vrl` 分区的裸内容中只有 `fw_lpm3`、`reserved for dieid` 等保留字段，版本下限的具体存放位置尚未确认，可能在 `oeminfo`、`version` 或 `bootfail_info` 中。2026-12-31 尝试用临时 FB 解锁 + Full OTA 直刷绕开 recovery 侧检查：9.1 ptable、完整包和工程机 9.1 VRL 对均写入成功，但设备黑屏、无法启动（无 eRecovery/fastboot），随后通过 COM1.0 + 完整 2.0.291 包恢复。**降级法基本被否决**，详见 [04-bootloader-unlock.md](04-bootloader-unlock.md)。

### Bootloader 锁

bootloader 有两层锁：FB Lock（fastboot 锁）和 USER Lock（用户锁）。本机两者都处于锁定状态。锁状态的判定逻辑、存放位置以及各种解锁尝试的结果见 [04-bootloader-unlock.md](04-bootloader-unlock.md)。

## 内核层防护

以下配置以设备内核中嵌入的 IKCONFIG 为准（从 `kernel.raw` 偏移 28957338 处提取，共 5,218 项）。早先使用的 `config_target_2023-04` 与之有 5 处实质冲突，不能作为依据。

### 已启用的防护

| 选项 | 影响 |
|---|---|
| `CONFIG_ARM64_PAN` | 用户态内存不能被内核直接访问 |
| `CONFIG_RANDOMIZE_BASE` | 内核镜像基址每次启动随机偏移 |
| `CONFIG_RANDOMIZE_MODULE_REGION_FULL` | 模块区域独立随机化 |
| `CONFIG_STRICT_KERNEL_RWX` | 内核代码段和只读段不可写 |
| `CONFIG_HARDENED_USERCOPY` | `copy_*_user` 检查边界 |
| `CONFIG_SLAB_FREELIST_RANDOM` | slab freelist 随机化 |
| `CONFIG_REFCOUNT_FULL` | 引用计数溢出检查 |
| `CONFIG_CC_STACKPROTECTOR_STRONG` | 栈 canary，最高强度 |
| `CONFIG_DEBUG_SPINLOCK` | spinlock 带 magic 值校验 |
| `CONFIG_CFI_CLANG` + `CONFIG_LTO_CLANG` | 控制流完整性，覆盖 55,821 个函数符号 |
| `CONFIG_PANIC_ON_OOPS` | 任何 oops 都直接重启，没有隔离 |
| `CONFIG_SECURITY_PERF_EVENTS_RESTRICT` | `perf_event_paranoid=3`，所有类型的 perf 事件都被拒绝 |
| `CONFIG_MODULE_SIG_FORCE` | 未签名的内核模块不能加载 |
| `CONFIG_HKIP_EARLY_RODATA_PROTECTION` | `.rodata` 由 hypervisor 保护，内核对它的写入会被静默丢弃 |
| SELinux | Enforcing，且 `CONFIG_SECURITY_SELINUX_DEVELOP` 未开启，`selinux_enforcing` 被编译为常量 1 |

### 未启用的防护

| 选项 | 状态 | 含义 |
|---|---|---|
| `CONFIG_VMAP_STACK` | 未设置 | 内核栈位于线性映射区，物理连续 |
| `CONFIG_SLAB_FREELIST_HARDENED` | 未设置 | freelist 指针未加密 |
| `CONFIG_DEBUG_LIST` / `CONFIG_DEBUG_OBJECTS` | 未设置 | 链表和对象无额外校验 |
| `CONFIG_USERFAULTFD` | 未设置 | 无法用 userfaultfd 控制时序 |
| `CONFIG_SYSVIPC` | 未设置 | 没有 shmget、msgget |
| `CONFIG_USER_NS` | 不存在 | 无法通过用户命名空间提权 |
| `CONFIG_KPROBES` | 未设置 | 无法使用 kprobe，这是 SukiSU 适配 4.14 时必须解决的问题 |
| `CONFIG_PROC_KCORE` | 未编译 | 没有 `/proc/kcore` |
| `CONFIG_HKIP_ADDR_LIMIT_PROTECTION` | 未编译 | 华为对 `addr_limit` 的变量级保护没有生效 |
| `CONFIG_HKIP_PROTECT_CRED` | 未设置 | cred 结构没有变量级校验，可以直接修改 |

### 华为专有机制

**HKIP**（Hypervisor-based Kernel Integrity Protection）是本机区别于通用 Android 内核的主要机制，在内核提权过程中造成了大量困难：

- `hkip_check_uid_root` 和 `hkip_check_gid_root` 被路径查找、`capable`、`prepare_creds`、`copy_process` 等路径调用。当某个任务的 cred 看起来是 root（uid、euid、suid 或 fsuid 为 0，或者 `cap_inheritable`、`cap_permitted` 非空），而该任务在 HKIP 位图中没有对应的许可位时，进程会被 `force_sig(SIGKILL)` 直接杀死。
- 许可位只在内核正常执行 `commit_creds` 时由 `hkip_update_xid_root` 通过 HVC 设置。位图本身位于 `.bss`，受 hypervisor 的 ROWM 保护，从内核侧写入会触发 SIGBUS。
- `hkip_compute_uid_root` 只检查 uid、euid、suid、fsuid、`cap_inheritable` 和 `cap_permitted`，不检查 `cap_effective`。这一差异成为最终绕过方案的入口。

**SELinux** 方面，由于 `CONFIG_SECURITY_SELINUX_DEVELOP` 未开启，`selinux_enforcing` 在编译期即为常量，`setenforce 0` 返回 `Invalid argument`，shell 域也没有任何 capability 的 allow 规则。

## 信息泄漏与写入通道（无 root 时）

2026-11-13 在 `uid=2000(shell)` 身份下逐项审计的结果如下，这些结果后来成为选择 CVE-2023-6241（一个纯用户态触发的 GPU 驱动漏洞）作为入口的原因。

| 通道 | 结果 |
|---|---|
| `/proc/kcore` | 不存在 |
| `perf_event_open` | `EACCES`，无例外 |
| `/proc/kallsyms`、`/proc/kmsg`、`dmesg` | SELinux 拒绝 |
| `/proc/iomem`、`/proc/kpageflags`、`/proc/vmallocinfo` | SELinux 拒绝 |
| `/sys` 目录遍历 | `find /sys/kernel -type f` 返回 0 个文件，SELinux 封锁了遍历 |
| `/proc` 根目录可读的 16 个文件 | 不含内核指针 |
| `/dev` 可写节点的 ioctl 面 | 逐个枚举，未发现指针泄漏 |
| zrhung `GET_STACK`（`/dev/hwlog_exception`） | 只返回栈顶哨兵值 |
| pstore | 只有上一次启动的 panic 日志 |
| KernelSnitch（futex 哈希计时侧信道） | 可以稳定泄漏 `mm_struct` 地址，但不能泄漏栈或 task 地址 |

写入方面，`fastboot oem unlock` 返回 `invalid command`，`/dev/block/by-name/*` 全部 `Permission denied`。
