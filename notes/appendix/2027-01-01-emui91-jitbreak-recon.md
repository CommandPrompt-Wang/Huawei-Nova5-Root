# EMUI 9.1 (4.9.154) 上的 JITBreak 可行性侦察（2027-01-01）

> 只读/离线工作。目标：把 2.0.291（4.14.116）上已跑通的 JITBreak（CVE-2023-6241 Mali kbase JIT grow race → 任意物理读写 → 清 seccomp/改 cred/加载 SukiSU-Nova 模块）适配到工程机 9.1.1.110（Android 9，内核 4.9.154）。相关背景见 [05-kernel-exploit.md](../05-kernel-exploit.md)。

## 1. 设备侧只读事实

- 在线设备 `2GX0119327000432`（工程机 9.1.1.110）：
  - `uname -a`：`Linux version 4.9.154 (jenkins@...) (gcc version 4.9.x 20150123) #1 SMP PREEMPT Thu Feb 20 00:35:21 CST 2020`
  - Android 9，`ro.build.display.id=SEA-AL00 9.1.1.110(C00E130R1P5log)`，security patch 2019-08-01，SELinux Enforcing
  - cmdline：`buildvariant=eng`、`bootlock=unlocked`、`userlock=locked`、`verifiedbootstate=orange`、`init=/eng/init`
  - `/sys/module/mali_kbase/version` = `r16p0-00cet5 (UK version 11.13)`；kbase 为内建（`/proc/modules` 只有 `balong_modem`）
  - `/proc/config.gz` 可读（35,059 B，已拉到 `tools\work\eng91_recon\config_91110.gz`）；`/proc/kallsyms` 地址全为 0（`kptr_restrict=2`）
- **设备实际配置（/proc/config.gz）要点**（与 HwFans 源码里的 `merge_orlando_defconfig` 有出入，设备为准）：
  - **没有** `CONFIG_LTO` / `CONFIG_CFI`（4.14.116 有；4.9 这代是 gcc 4.9）
  - `CONFIG_HKIP_ATKINFO=y`（HKIP 仍在）
  - `CONFIG_THREAD_INFO_IN_TASK=y`、`CONFIG_SECCOMP=y` + `CONFIG_SECCOMP_FILTER=y`
  - **`CONFIG_MODULE_SIG=y` + `CONFIG_MODULE_SIG_FORCE=y` + `CONFIG_MODULE_SIG_ALL=y` + `CONFIG_MODULE_SIG_SHA512=y`**（模块签名强制；注意 HwFans 的 defconfig 里这是“not set”，设备实际不同）
  - `CONFIG_MODULE_FORCE_LOAD=y`、`CONFIG_KEYS=y`、`CONFIG_KALLSYMS=y` + `KALLSYMS_ALL=y`
  - `CONFIG_RANDOMIZE_BASE=y`、`CONFIG_ARM64_VA_BITS=39`、`CONFIG_SLAB_FREELIST_RANDOM=y`、`CONFIG_SLUB_DEBUG=y`、`CONFIG_HARDENED_USERCOPY=y`、`CONFIG_PANIC_ON_OOPS=y`、`CONFIG_DEBUG_RODATA=y`
  - `CONFIG_MALI_MIDGARD=y` + `CONFIG_MALI_GONDUL=y`（Bifrost）
  - 没有 `CONFIG_USERFAULTFD` / `CONFIG_IO_URING`

## 2. 9.1 内核源码

- 官方源码包：`D:\Users\CommandPrompt\Downloads\SEA-AL00-TL00_PIE_EMUI9.1.1_opensource.tar.gz`（482,648,467 B）。tar 清单（117,945 项）已存 `tools\work\eng91_recon\src911_tar_list.txt`。
- 关键目录：`Code_Opensource/kernel/drivers/gpu/arm/bifrost-r16p0-00cet5/`（已单独解出到 `H:\解锁\Huawei.res\emui91_probe\mali_r16p0\`）。`kernel/Makefile` 为 4.9.154。
- **`kbase_jit_grow` 在 `mali_kbase_mem.c:2999`**，结构与 2.0.291 的 r18p0 一致，同样存在 CVE-2023-6241 的竞态窗口：
  - 取 `kbase_gpu_vm_lock` → 计算 `old_size`/`delta` → 在 `while (kbase_mem_pool_size(pool) < pages_required)` 里 `kbase_mem_pool_unlock` + `spin_unlock(&kctx->mem_partials_lock)` + `kbase_gpu_vm_unlock`，调用 `kbase_mem_pool_grow`，再重新加锁；
  - 恢复后**不重新检查 `reg->gpu_alloc->nents`**，继续按旧的 `delta`/`old_size` 调 `kbase_alloc_phy_pages_helper_locked` 和 `kbase_mem_grow_gpu_mapping` → 尾部多出“已分配、未映射”的页。
  - `KBASE_IOCTL_MEM_JIT_INIT`、`KBASE_IOCTL_MEM_COMMIT`、JM soft job `BASE_JD_REQ_SOFT_JIT_ALLOC` 在 r16p0 里都有（`mali_kbase_ioctl.h:48`、`mali_base_kernel.h:693`、`mali_kbase_softjobs.c:1527`）→ 触发/悬空映射这两步的接口存在。

## 3. 与 4.14.116 profile 的差异待办（下一步）

2.0.291 的 exploit（`D:\Project\JITBreak\upstream\root\exploit\cl_root.c`）里写死的 profile 常量是 4.14.116 的，9.1 需要重新求值：

| 需要适配的点 | 4.14.116 的值 | 9.1 / 4.9.154 怎么来 |
|---|---|---|
| `_text` 与各符号偏移（`linux_banner`、`builtin_trusted_keys`、`policydb`、`current_mapping`、`avc_ss_reset`、`hkip_*_bits`、`module_sig_check`） | 见 [05-kernel-exploit.md](../05-kernel-exploit.md) “关键偏移与符号” | 从 `eng91_kernel.bin` 解压后的 vmlinux 提取 kallsyms / 反汇编求偏移 |
| `task_struct` 大小与 `cred`/`seccomp`/`pid`/`comm` 偏移 | 大小 0x1140、seccomp +0xaa8、pid +0x830、cred +0x9f8 | 4.9.154 + 9.1 配置重新算（编译 offsetof 小工具或反汇编内核镜像） |
| `cred` 布局（uid 区、cap 位、security 指针） | uid@4、security@0x78、cap cp[13]/[14] | 4.9.154 的 `struct cred`（注意 gcc 4.9 下的排布） |
| HKIP 代码路径与位图地址 | 4.14.116 的 `hkip_check_uid_root` / 位图 | 4.9.154 的 HKIP 实现（`hkip` 符号） |
| SELinux `policydb` / `allow_unknown` / `current_mapping` | allow_unknown @ +0x1DC、92×136 项 | 4.9.154 的 SELinux 结构（可能不同） |
| `module_sig_check` / 加载模块路径 | 4.14 内联在 load_module | 4.9.154 的 `load_module`/`module_sig_check`（MODULE_SIG_FORCE=y，需要 `add_key` 进 builtin_trusted_keys 或用已签名模块） |
| kbase r16p0 与 r18p0 的 ioctl/结构差异 | r18p0（2.0.291） | r16p0 源已解出，逐项对照 |
| `_text` 物理地址与线性映射（KASLR） | `_text` 0xffffff8008080000 / phys 0x80000 | 由 `linux_banner` 物理扫描定位，再按 4.9.154 偏移计算 |

## 4. 4.9.154 kallsyms 符号表（离线提取）

- 解压内核镜像：`91eng\eng91_kernel.bin` 解压得 `eng91_kernel_decompressed.bin`（0x30bb008 B，arm64 Image，header `text_offset=0x80000`、`image_size=0x360e000`）。
- kallsyms 表（配置 `KALLSYMS_BASE_RELATIVE=y`、无 `ABSOLUTE_PERCPU`）：
  - `kallsyms_token_table` 0x25aea00、`token_index` 0x25aee00（256×u16）；
  - `kallsyms_markers` 0x25ad800（u64 × 563）；
  - `kallsyms_num_syms` 0x23e4800 = **144082**；`kallsyms_names` 0x23e4900；
  - `kallsyms_offsets` **0x2357b00**（u32 × 144082），`relative_base` 字段 = 0（相对 `_text`）。
- 踩坑记录：offset 数组起点不能直接用 `num_syms前 - 4*n` 来算（那样是 0x2357cb0，差 108 项）；按名字配对校准后正确起点是 0x2357b00。核对：`_text`=0、`linux_banner`=0x2183010 与镜像中唯一一处 `Linux version 4.9.154` 字符串的文件偏移一致。
- 已导出符号表：`tools\work\eng91_recon\syms_9110.txt`（`offset kindname`，offset 为相对 `_text` 的字节偏移）。
- 关键符号（相对 `_text`）：

| 符号 | 4.9.154 偏移 |
|---|---|
| `_text` / `_head` | 0 |
| `linux_banner` | 0x2183010 |
| `__start_rodata` / `_etext` / `__end_rodata` | 0x2183000 / 0x2180000 / 0x2977000 |
| `builtin_trusted_keys` | 0x31d1070 |
| `policydb` | 0x32089f8 |
| `avc_ss_reset` | 0x56d1fc |
| `selinux_enforcing` | 0x320556c |
| `current_mapping` / `current_mapping_size` | 0x3208c30 / 0x3208c28 |
| `hkip_check_uid_root` / `hkip_update_xid_root` | 0xf80da0 / 0xf80c00 |
| `hkip_uid_root_bits` / `hkip_gid_root_bits` | 0x32aa000 / 0x32ab000 |
| `commit_creds` / `prepare_kernel_cred` | 0x1d133c / 0x1d1888 |
| `init_task` / `init_cred` | 0x2da3900 / 0x2db16f8 |
| `module_sig_check` | 缺（4.9 的实现路径不同，待查 `kernel/module*.c`） |

4.14 的 profile 常量（结构体偏移等）在这里不能复用，需要在 4.9.154 上重新求值。

## 5. 结论（阶段性）

- 9.1 的 kbase r16p0 **仍然存在 CVE-2023-6241**（`kbase_jit_grow` 代码与 2.0.291 同构），触发路径所需的 ioctl 都在 → 漏洞利用本身在 9.1 上大概率可用，下一步是离线把 4.9.154 的符号偏移和结构体偏移算出来，并对照 r16p0 与 r18p0 的差异。
- 9.1 比 2.0.291 少 LTO/CFI，理论上对 exploit 更友好；但 `MODULE_SIG_FORCE=y` 与 HKIP 仍在，模块加载和提权后的步骤需要按 9.1 的实际内核（4.9.154）重做。
- 未做任何设备写入/重启；只读拉取了 `/proc/config.gz` 和模块信息。
