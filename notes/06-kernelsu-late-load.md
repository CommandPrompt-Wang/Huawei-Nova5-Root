# [SukiSU-Nova](https://github.com/SukiSU-Ultra/SukiSU-Nova) 的 late-load 适配与当前 root

[05-kernel-exploit.md](05-kernel-exploit.md) 描述的提权只赋予当前进程 uid=0。要让管理器和其他应用持续使用 root，还需要一个常驻内核的权限服务。本机选择的方案是把 SukiSU-Nova 的 `kernelsu.ko` 编译到 4.14.116 内核上，在 exploit 进程中直接装入运行中的内核；这种不修改 boot 分区的方式，在 SukiSU 管理器中称为"越狱模式"。本文说明适配过程要解决的三个内核限制（签名强制、缺少 kprobe、HKIP 的 `.rodata` 保护）、exploit 与模块如何衔接，以及当前 root 的能力边界。

## 内核前提

内核配置决定了适配路线。`CONFIG_KPROBES` 未开启，SukiSU 主线依赖的 kprobe 钩子无法使用，模块必须改用其他挂钩方式；`CONFIG_MODULE_SIG_FORCE` 开启，模块必须带有可追溯到受信任密钥的签名；`CONFIG_MODVERSIONS` 开启，vermagic 必须与内核一致（`4.14.116 SMP preempt mod_unload modversions aarch64`）；`CONFIG_LTO_CLANG` 与 `CONFIG_CFI_CLANG` 开启，编译工具链受到约束；`CONFIG_HKIP_EARLY_RODATA_PROTECTION` 开启，内核 `.rodata` 受 hypervisor 保护（见下文）。内核没有 `kheaders`，因此模块编译使用华为公开的 4.14.116 源码树（仓库 `root/kernel/`），配置取自设备的 `/proc/config.gz`。

## 模块签名：向密钥环添加证书

内核通过 `module_sig_check()` 验证模块签名，要求签名能追溯到 `builtin_trusted_keys` 密钥环中的证书。本研究没有修改校验代码，而是让这个密钥环接受自己的证书：

1. 从 `builtin_trusted_keys` 符号读出密钥环地址，用任意物理读写把该 `struct key` 的 `perm` 字段（偏移 0x90）改为 `0x3f3f3f3f`，允许向密钥环写入；`restrict_link` 字段（偏移 0xe0）为 0，无需处理。
2. 生成 RSA-2048 密钥与自签名 X.509 证书（`keyUsage=digitalSignature`），通过 `add_key` 系统调用以 `asymmetric` 类型加入密钥环。
3. 按内核要求的格式签名模块：`openssl cms -sign -binary -noattr` 生成 DER 签名（不能带认证属性），依次拼接 `模块 || 签名 || struct module_signature（12 字节）|| "~Module signature appended~\n"`（28 字节）。

`add_key` 与 `finit_module` 都需要权限，必须在 exploit 进程仍持有全部 `cap_effective`、且 cred 已改回 uid 2000 的阶段完成。若在篡改的 uid=0 凭据下打开证书文件，进程会被 HKIP 终止。

## 4.14 内核上的适配

### 系统调用挂钩

没有 kprobe 时，模块直接替换 `sys_call_table` 中以下表项，并保存原始函数地址以避免递归：`setresuid`（147）、`execve`（221）、`execveat`（281）、`newfstatat`（79）、`faccessat`（48）、`reboot`（142）。管理器安装时，zygote 子进程调用 `setresuid` 切换到管理器 uid，模块据此为管理器安装 `[ksu_driver]` 文件描述符；管理器随后读取 `KSU_GET_INFO_FLAG_LATE_LOAD` 标志，在界面上显示"越狱模式"。

### HKIP 对 .rodata 的保护

内核在 `setup_arch()` 之后调用 `mark_constdata_ro()`，把 `.rodata` 注册给 hypervisor 保护，`sys_call_table` 位于其中。表现为：模块经 fixmap 写入 `sys_call_table` 时 `copy_to_kernel_nofault()` 返回成功，但读回的仍是旧值；从物理地址直接写入该页则触发写保护错误。

解决方法是在写入前调用 `hkip_hvc3(0xC6001033, page, PAGE_SIZE)` 向 hypervisor 申请取消该页的只读保护，写完后以 `hkip_hvc3(0xC6001030, page, PAGE_SIZE)` 重新注册；实测两者都返回 0，六个表项全部写入成功。备用的单次写入接口 `hkip_hvc3(0xC6001057)` 返回不支持；把 `sys_call_table` 整页复制到模块可写页、仅改 PTE 物理页帧号的方案保留在模块中作为后备，未使用。

### 为调试保留的改动

最终模块保留了三处调试改动：去掉模块初始化末尾的 `kobject_del`，使 `/sys/module/kernelsu/parameters/allow_shell` 在加载后仍然存在；`allow_shell` 参数权限设为 0644，可运行时切换；调试日志缓冲区 `ksu_dbg_str` 扩大到 32 KiB，对应的 `ksu_log_flush_fn()` 分配缓冲区时必须使用 `sizeof(ksu_dbg_str)`，否则管理器打开时会因堆溢出而 panic。

## exploit 与模块的衔接

`cl_root` 在同一次运行中完成提权与模块加载，顺序如下：

1. 利用 CVE-2023-6241 建立任意物理读写，扫描物理内存找到当前进程的 cred；
2. 把 cred 调整为 uid=2000 + `cap_effective` 全部能力（shield-free 设置，绕过 HKIP 检查，见 [05-kernel-exploit.md](05-kernel-exploit.md)）；
3. 应用 SELinux 绕过：置位 `policydb` 的 `allow_unknown` 位、清空 `current_mapping` 表，使 capability 与文件访问检查放行；
4. 打开证书文件，`add_key` 将证书加入 `builtin_trusted_keys`；
5. 以参数 `allow_shell=1` 调用 `finit_module` 加载签名后的 `kernelsu_signed.ko`；
6. `setresuid(0,0,1)` 经由内核正常的 `commit_creds` 路径获得带 HKIP 许可位的 root。

SELinux 绕过必须先于 `add_key`：shell 域的 `add_key` 在绕过前会被拒绝（EACCES），证书进不了密钥环，随后的 `finit_module` 就会因缺少签名密钥而失败（ENOKEY）。而绕过必须晚于第 2 步：在篡改的 uid=0 凭据下打开证书文件会触发 HKIP。这一顺序使全新启动后一次运行即可完成全部流程。

判断成功的标志是 `/proc/modules` 中 `kernelsu` 达到 `Live`（或日志出现 `finit_module ret=0`）。模块刚加载时状态为 `Loading`，此时 `finit_module` 尚未返回、sucompat 未就绪，`su` 会报 `inaccessible or not found`。`get-root.ps1` 等待 `Live` 后再验证；若启动时模块已处于 `Loading`，则等待其变为 `Live`，不会重复调用 `finit_module`。若一次尝试未能加载模块，脚本结束该尝试并重试。

模块版本为 SukiSU-Nova v3.0.1（内核侧 35204，UAPI 7）；管理器须用 JITBreak 特供版 v3.0.0（35199，UAPI 7，见 [../root/README.md](../root/README.md)）。官方管理器 v3.0.0（35000-6，UAPI 6）与本内核不匹配，不能用于刷写模块。

## 管理器与 su 的可用性

管理器的 root 功能依赖 `/data/adb/ksud`（SukiSU-Nova v3.0.0 发布包中的 `ksud-aarch64-linux-android`，`ksud --version` 输出 `ksud 3.0.0 (uapi: 6)`）。缺少该文件时管理器显示"获取 Root 失败"。

`adb shell` 下使用 `su` 需要三个条件同时满足，缺一即失败：

1. shell（uid 2000）在允许范围内。非调试构建默认 `allow_shell=false`，sucompat 不接管 shell 的请求；加载模块时以 `allow_shell=1` 参数开启。
2. `/data/adb/ksud` 存在。内核的 sucompat 只有在该文件存在时才把对 `/system/bin/su` 的执行重定向到 ksud。
3. `faccessat` 检查被放行。bionic 的 `execvp` 在调用 `execve` 前先用 `faccessat` 检查可执行权限，而 `/system/bin/su` 的 SELinux 标签不允许 shell 域访问，检查失败会直接报错，`execve` 钩子没有机会运行。模块的 `ksu_handle_faccessat_sucompat()` 对允许的 uid、路径 `/system/bin/su` 且 ksud 存在的情况直接返回成功，随后的 `execve` 由钩子重定向到 ksud。

三个条件满足后，`adb shell 'su -c id'` 返回 `uid=0(root) gid=0(root) groups=0(root) context=u:r:shell:s0`。

管理器进程如果在模块加载前已经启动，会保留加载前的 KernelSU 状态，界面不显示"越狱模式"；强制停止并重新打开 `com.sukisu.nova` 后，管理器重新读取 `KSU_GET_INFO_FLAG_LATE_LOAD`。

## 稳定性

模块加载后曾出现过以下问题，均已定位并解决：

- **exploit 进程的页表损坏**。`map_phys()` 窗口会在 `xqroot` 的 mm 中留下 GPU 风格的 PTE。`xqroot` 的 Mali 线程（`mali-utility-wo`、`mali-mem-purge` 等，均属于该进程）在 GPU 内存清理时会访问这些 PTE，触发 `BUG: Bad page map`；fork 或退出也会触发同类问题。`verify_root()` 在所有 `map_phys()` 调用结束、`setresuid` 之后、进入 su daemon 之前调用 `gpu_clear_ptes(g_cand_va)` 清零窗口 PTE，使后续线程和子进程看到干净的页表。su 守护进程仍在 `cl_root` 进程内，每接受一个连接仍会 fork，但子进程复制的是清理后的页表。模块的 `su` 不依赖该守护进程；`xqsu` 是旧客户端，日常请使用模块的 `su`。`xqroot` 仍建议保持运行，其 GPU 上下文仍有悬空映射。
- **调试日志缓冲区溢出**，见上文"为调试保留的改动"。

## 当前 root 的能力边界

模块的 sucompat 授予 uid 0 和全部 capability。基础模块的 `su` 域是 `u:r:shell:s0`（4.14 上 SukiSU 的 sepolicy 编辑是空实现）；加载完整模块 `kernelsu_signed_selinux.ko`（合并了路线 1 与路线 3）后，域变为 `u:r:ksu:s0`，`setenforce` 也能通过 COW 策略接口切换整份策略的 permissive 状态，见 [08-selinux-policy-edit.md](08-selinux-policy-edit.md)。

| 操作 | 结果 |
|---|---|
| `dmesg` | 可用 |
| `/proc/kallsyms` | 可读，地址显示为 0（`kptr_restrict=2`） |
| `/proc/iomem`、`/sys/kernel` | 可读 |
| 列出 `/data/system`、`/data/data` | 可用 |
| 读取块设备（如 `/dev/block/by-name/nvme`） | 可用 |
| `chcon` 到 `system_file`、挂载 tmpfs、向其他进程发送信号 | 可用 |
| 写 `/data/adb`、管理器的 root shell | 可用 |
| `setenforce 0` | 基础模块下为 `Invalid argument`（内核未开启 `CONFIG_SECURITY_SELINUX_DEVELOP`）；加载完整模块后可用，由路线 3 接管 `/sys/fs/selinux/enforce` 并调用路线 1 把全部类型设为 permissive，`setenforce 1` 恢复进入 permissive 前的快照。见 [08-selinux-policy-edit.md](08-selinux-policy-edit.md) |
| 修改 `/system`、`/vendor` | 不可行：根文件系统是 dm-verity 保护的只读 erofs，`/system` 不是独立挂载点 |
| `perf_event_open` | 拒绝（`perf_event_paranoid=3`） |
| `/proc/kcore` | 不存在 |
| 在 shell 中 `insmod` | 模块签名强制，未测试 |
| `ptrace` 其他域的进程、修改 SELinux 策略、写入块设备分区 | 未测试，可能被域策略拒绝 |

这些结果与 2026-11 无 root 时期的审计不同：当时的"全部拒绝"是在旧 su 守护进程（`cap_effective` 为 0）下测得的。

要把进程域从 `u:r:shell:s0` 换成独立的 su 域，或进入 permissive 模式，有三条已知路线；路线 1 与路线 3 已实施并合并进同一个模块，路线 2 未实施：

1. **在模块中实现 sepolicy 的编辑与加载。** SukiSU 在较新的内核上通过修改 SELinux 策略创建 `u:r:ksu:s0` 域；本机 4.14 模块中这部分原本是空实现。由于策略数据在 prmem 只读内存且无法重载，最终采用写时复制（COW）编辑 live policydb 的方案，已验证可用——**见 [08-selinux-policy-edit.md](08-selinux-policy-edit.md)**。
2. **在内核中直接绕过 AVC 检查。** [llccd 的 temproot-huawei](https://github.com/llccd/temproot-huawei) 展示了不修改策略文件的做法：清空 `current_mapping` 表并置位 `allow_unknown`，使权限检查按允许处理。exploit 的提权阶段已经部分使用了这一方法，但只对当前进程生效；要持久生效，需要把这两处修改做成模块加载时的固定操作，并处理 `avc_ss_reset` 缓存清除。
3. **在 sucompat 中拦截 `setenforce`。** `selinux_enforcing` 是编译期常量，`setenforce 0` 在内核侧必然失败；sucompat 拦截 `setenforce`/`getenforce` 并用模块内模拟位应答。路线 1 完成之后，路线 3 改为在 `setenforce 0` 时调用路线 1 的 COW 接口把 policydb 中所有类型设为 permissive（真实影响 AVC 判定），在 `setenforce 1` 时恢复进入 permissive 之前的快照。该实现已并入完整模块 `kernelsu_signed_selinux.ko`，见 [08-selinux-policy-edit.md](08-selinux-policy-edit.md) 路线 3。

三条路线的关系：路线 1、2 是内核侧的基础方案，路线 3 建立在 sucompat 钩子之上，实现成本最低。当前目标（adb shell 下可用的 root、管理器管理、读取数据）已经达成；路线 1 落地后，`ctl.start/ctl.stop` 等需要特权限定域的操作也已可用；路线 3 与路线 1 合并后，`setenforce` 接口可以真正切换整份策略的 permissive 状态。

## 恢复方法

late-load 的模块在重启后消失，`/data/adb/ksud` 和允许列表在普通重启后保留。恢复时在仓库根目录运行 `get-root.ps1`，脚本会推送所需文件、循环执行 exploit、实时显示完整日志并验证 root；手动步骤见 [root/README.md](../root/README.md)。

## 9.1（4.9.154）上的适用性：不可行

本文的 late-load 路线依赖设备内核的导出符号表与可写签名通道，这些前提在 9.1.1.110（4.9.154）上不成立：内核镜像的 `__ksymtab`/`__kcrctab` 整段为 0（`find_symbol("module_layout")` 直接 `BUG()`），伪造 ksymtab 需写 `.rodata` 而 `HKIP_EARLY_RODATA_PROTECTION` 从物理地址写即 SIGBUS（2.0.291 的解法 `hkip_hvc3(0xC6001033, page)` 需要 EL1，用户态 exploit 无法调用）；内置内核路线（RKSU/SukiSU manual hooks）又被 fastboot/bootloader 的华为签名校验拦住。完整的判定与依据见 [appendix/2027-01-02-emui91-jitbreak-validation.md](appendix/2027-01-02-emui91-jitbreak-validation.md)。9.1 上的可用 root 是 JITBreak 每次开机运行（见同文 §1）。
