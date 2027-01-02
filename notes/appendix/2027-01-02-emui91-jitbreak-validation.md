# 2027-01-02 EMUI 9.1（9.1.1.110 / 4.9.154）JITBreak 设备验证与 KernelSU 路线判定

承接 [2027-01-01 的只读侦察](2027-01-01-emui91-jitbreak-recon.md)。本文是 9.1 JITBreak 设备验证与 KernelSU 可行性判定的最终汇总；逐过程的流水账在工作区 `H:\解锁\Huawei\JITBREAK-9110-HANDOFF.md`（§1–§60+，不入库）。

**结论速览**

1. **JITBreak 在 9.1.1.110（4.9.154 / Mali r16p0）上完整走通**：物理 R/W → cred → root → shield-free → SELinux bypass → `add_key` → `setresuid`，全部设备实测；同一 exploit 换符号偏移后在 9.1.1.185 内核上也能跑通。
2. **KernelSU（SukiSU/RKSU）在 9.1 上三条路线全部不可行**：LKM（内核 ksymtab 被清空 + rodata 保护）、内置内核（fastboot/bootloader 只认华为签名包格式）、su 域 hkip debugfs（沙箱测试接口）。
3. BL 线只读调查完成：bootloader 日志分析、fastboot 命令面黑盒探测、RAM 扫描（无 fastboot 明文）、锁状态来源（HMAC 保护的 oeminfo）。

设备：工程机 `2GX0119327000432`，`SEA-AL00 9.1.1.110(C00E130R1P5log)`，Android 9，内核 4.9.154（gcc 4.9，2020-02-20），Kirin 810，Mali kbase r16p0-00cet5，FBLOCK=0 / USER LOCKED，bootloader 日志确认 `hwdog_certify.lock_state` 来自 HMAC 保护的 oeminfo。

## 1. JITBreak 9.1 验证

### 1.1 与 2.0.291（4.14.116）profile 的差异

| 项 | 9.1.1.110 |
|---|---|
| task_struct：pid/tgid | 0x718 / 0x71c |
| real_cred / cred | 0x8e8 / 0x8f0 |
| comm（0x8f8）/ 扫描范围 | 0x800..0xa40 |
| seccomp.mode | 0x9b8（TIF_SECCOMP bit 11 @task+0） |
| cred.security | 0x78 |
| memstart_addr 物理 | `0x22000a8`（`_text`=0x80000 + 0x21800a8） |
| builtin_trusted_keys 物理 | `0x3251070`（运行时对象在高位 RAM，经指针二次解析） |
| policydb 物理 / allow_unknown | `0x32889f8` / +0x1cc |
| current_mapping_size / current_mapping | `0x3288c28` / `0x3288c30`（条目数 = 60，动态读取） |
| linux_banner | 0x2183010 |
| libGLES_mali GOT（open / __open_2 / ioctl，.rela.plt r_offset） | 0x293fa98 / 0x293fa88 / 0x293fcf8 |
| kbase UK version / `base_jd_atom_v2` | 11.13（非 11.16）；**无尾随 `u8 thro`**（sizeof 48） |

9.1 运行期特有的适配（相对 2.0.291 的 cl_root.c）：

- 9.1 的 libGLES_mali **不调用** `KBASE_IOCTL_MEM_EXEC_INIT`：必须在 `SET_FLAGS` 之后、任何 `MEM_ALLOC` 之前手动调 `do_jit_init_after_exec()`，否则 `kbase_region_tracker_init_jit_64` 收缩 same-VA 区导致 rbtree 不一致（mmap 报 "Enclosing region not found"）。
- r16p0 的 `kbase_get_unmapped_area` 拒绝 MAP_FIXED/非零地址 → 只能 `mmap(NULL,…)`；`MEM_ALLOC` 返回 cookie（64 位强制 SAME_VA），mmap 用 cookie 作 pgoff。
- fresh context 需要先 mmap 跟踪页（offset `3<<12`，`PROT_NONE|MAP_SHARED`）才会设置 `kctx->process_mm`。
- KASLR 生效：`memstart_addr`/LMAP 每次启动不同，固定物理地址 `0x22000a8` 探测可靠；banner→base→memstart 的链式定位有效。
- 未测：app 域 seccomp 清理分支（验证走的是 su 域降权，无 seccomp）。

### 1.2 设备验证

用 `run2000` 启动器（`setgid(2000)+setgroups(0)+setuid(2000)` 后 exec）以 uid 2000 跑 exploit（SELinux 上下文继承自 adbd，eng 下为 `u:r:su:s0`）：

```
cred cand: phys=0x47130c0 usage=76 … uids=2000..2000
*** ROOT: getuid=0 geteuid=0 getgid=0 ***
memstart_addr=0xffffffd300000000 LMAP=0xffffffed00000000
builtin_trusted_keys VA=… phys=0x212532e00   perm 1f0b0000 -> 3f3f3f3f   restrict_link 0
cm_size=60 … cm cleared (60 entries)   policydb+0x1cc: 0x0 -> 0x2
cert read n=792    add_key(self) ret=741011181 errno=0
finit_module open fd=-1 errno=2        （无 4.9.154 的 kernelsu.ko，见 §2）
setresuid(0,0,1)=0 getuid=0 euid=0
=== ROOT SHIELD-FREE OK -> su daemon ===
```

- 物理读写 alias 测试多次通过；`JITBREAK_POST_CMD` 可在 root 分支执行任意命令后退出（用于 `dd` 内核分区）。
- 偶发 **SIGILL**（rc=132）：大范围扫描与 cred 扫描路径都会偶发（内核只打印 `potentially unexpected fatal signal 4`），重试即可成功；块扫描脚本按"rc=132 继续下一块"处理。
- `add_key` 偶发 EACCES（重试即成功）。
- 9.1.1.185 内核上同样跑通（符号偏移不同，见 §6；用 `vmlinux-to-elf` 从解压 Image 重建 ELF 求得）。物理地址：`memstart_addr 0x12000a8`、`builtin_trusted_keys 0x223cba0`、`current_mapping_size/current_mapping 0x22745d8/0x22745e0`、`policydb 0x22743a8`；`linux_banner` 的 `_text` 偏移为 0x1183010（.110 为 0x2183010）。

## 2. KernelSU（SukiSU-Nova / RKSU）：三条路线均不可行

### 2.1 LKM（`kernelsu.ko` late-load）——不可行

- 设备 `.110` 内核镜像的 `__ksymtab`（0x28ff138–0x2916a38）与 `__kcrctab`（0x2928468–0x29340e8）**整段为 0**（`__kstrtab_*` 字符串正常）→ 内核没有可用的导出符号表。
- 4.9 `kernel/module.c` 语义：`simplify_symbols()` 只对 `SHN_UNDEF` 走 `resolve_symbol()` → **把模块 symtab 的内核符号改成 `SHN_ABS` + 运行时地址（`LMAP+0x80000+符号偏移`，exploit 现算现改）可以跳过符号解析**——已实测：patch `printk` → SHN_ABS 成功。
- 但 `load_module → check_modinfo → check_modstruct_version()` 仍要 `find_symbol("module_layout")`；4.9 的 `find_symbol` 对 ksymtab 用 bsearch，全零表（name=NULL）一比较即崩。绕过只能**伪造 ksymtab**（写 rodata 0x28ff138）或 patch `check_modstruct_version`（写 text）。
- 伪造 ksymtab 的写入被 **`CONFIG_HKIP_EARLY_RODATA_PROTECTION`** 拦：实测写 `.rodata` 物理页触发 SIGBUS（进程死、内核不 panic）。2.0.291（4.14）当时是在**模块内**调 `hkip_hvc3(0xC6001033, page)` 临时解保护——那是 EL1 hvc，用户态 exploit 发不了；而要发 hvc 又得先有内核代码执行，鸡生蛋。
- MODVERSIONS 本身不是死卡：`check_version()` 对 `__versions` 中缺失的条目只 `pr_warn_once` 放行；真正的死卡只有 `module_layout` 那次 `find_symbol`。
- 附带：SukiSU/RKSU 没有 4.9 端口；华为 9.1 开源包不全（缺 `bl31_log.c`、`contexthub/protocol.h`、`shell_dbg.c`、`playback.c`、`hisi-clk-debug.h`、`build/tools/signkernel/extract-cert` 与 GCC 插件 .so），编不出完整 vmlinux/`Module.symvers`；设备镜像 ksymtab/kcrctab 为 0 也取不到 CRC。不过用 `merge_orlando_defconfig` + LineageOS GCC 4.9 可以编出与设备 vermagic 一致（`4.9.154 SMP preempt mod_unload modversions aarch64`）的完整内核（见 §2.2），`Module.symvers` 10406 条——编**模块**的材料其实是够的，死点只在加载侧。

### 2.2 内置内核（RKSU/SukiSU manual hooks）——被启动校验拦

内核构建（WSL Ubuntu-24.04）：

- 源码：`SEA-AL00-TL00_PIE_EMUI9.1.1_opensource.tar.gz`（华为官网 9.1.1 包）。**必须在 Linux/ext4 解压**：Windows NTFS 会吞掉 12 组仅大小写不同的文件（`xt_dscp.h`/`xt_DSCP.h` 等）。
- 配置用内核自带 **`arch/arm64/configs/merge_orlando_defconfig`**（唯一 defconfig）：`GCC_PLUGIN_*` 子项、`HUAWEI_CFI`、`MODULE_SIG`、`SYSTEM_TRUSTED_KEYRING`、`HISI_KERNEL_BL31_LOG`、`CONTEXTHUB_SHELL/PLAYBACK/CHRE`、`HISI_CLK_DEBUG/TRACE` 均为关——正好避开缺插件/缺源码的坑（设备 `/proc/config.gz` 是 eng 配置，这些是开的，直接用会撞缺文件）。
- 工具链：LineageOS `android_prebuilts_gcc_linux-x86_aarch64_aarch64-linux-android-4.9`（gcc 4.9.x 20150123，与设备 version 串一致）；`HOSTCFLAGS=-fcommon`（host dtc 的 yylloc）；缺 `-I` 的头通过"编译→找缺头→symlink 到 `~/incs`→`KCFLAGS=-I~/incs`"自动循环补齐约 40 个。
- 产物：vmlinux 310MB、`Module.symvers`（10406 条）、`Image` 32,135,176 B、`Image.gz` 11,963,741 B。

刷入被两道校验拦：

- **fastboot 侧**：9.1.1.110 stock fastboot 的 `flash kernel` 只接受**华为签名的包格式镜像**——`fastboot flash kernel` 自编/RKSU/dd 备份（无 4KB 安全头）一律 `image verification error`；华为更新包里的 `KERNEL` 条目（25,165,824 B = 0x1000 安全头 + `ANDROID!` boot image + AVB0@0xbbc000 + AVBf@0x17fffc0）能通过（实测 9.1.1.185 包 KERNEL 刷入后正常启动）。`flash` 命令本身是通的（对不存在分区报 `partition length get error`）。
- **boot 侧**：从 Android root `dd` 写 kernel 分区——`dd` 未签名 RKSU 内核 → **启动失败**（卡 logo / panic-WDT 路径 → fastboot）；`dd` 原厂 `.110` eng 内核（自带 AVB0/AVBf 的华为签名）→ **正常启动**（多次验证，包括从 .185 恢复 .110 的流程）。→ bootloader 校验的是**镜像自带的华为签名**，不是与 vbmeta 的 digest 绑定；没有华为私钥就换不了自编内核。

### 2.3 su 域 `/sys/kernel/debug/hkip`（工程机限定）——沙箱接口

- `.110` eng 配置有 `CONFIG_HKIP_ATKINFO_DEBUGFS=y`（零售 `merge_orlando_defconfig` 未开）→ 零售机无此接口，这条路对零售机天然不适用。
- 接口：`el1_addr` + `el1_doubleword`（EL1 读写）、`el1_ipa`、`el1_rosym_addr/el1_func_addr/el1_var_addr/el1_sandbox_addr`（四个预设测试页）、`hvc`、`permissive/prot_lvl/version`（只读）等。
- 读路径：写 `el1_addr` 后 `cat el1_doubleword`，检查函数只做 `AT S1E1R/W` 翻译测试（无范围判断）。实测：`el1_rosym_addr`（linux_banner，读到 "Linux ve"）与 `memstart_addr` 可读；真实内核符号（selinux_enforcing / init_task / init_cred 的 EL1 VA）→ `EINVAL`（翻译失败）——**只放行驱动自己映射的那几个测试页**。
- 写路径：对 `el1_var_addr` 写入后读回原值（写未生效，语义未明）。
- `hvc` 文件：写什么数就 `hvc #0` 什么 fn，**x1..x5 硬编码为 0**（`hvc_set` @0x1181328）→ 无法传 page/size，`0xC6001030/0xC6001033` 返回 2（参数无效）。内核里 `hkip_unregister_ro_mod(page,size)` 确实会调 `hkip_hvc3(0xC6001033, page)`，但那是内核侧函数，debugfs 没有传参通道。
- 结论：沙箱测试接口，不能当通用内核读写或带参 HVC 通道。

## 3. RAM 扫描：无 fastboot 明文

- 覆盖：低段 `0x0–0xd0000000` 大部分 + 高位 RAM **`0x100000000–0x220000000` 全部**（28 块 rc=0）。反复 SIGILL 的块：`0xecd0000–0x19000000`、`0x2c000000–0x30000000`（未完成，但与结论无碍）。
- **结论：没有 stock fastboot 明文残留**。命中分类：
  - `ANDROID!` → OTA/更新元数据字符串表（`SYSTEM_VERSION`、`UPDATE_AUTH_TOKEN`、`OEMINFO_FACTORY_PRODUCT…` 等）；
  - 成组 `fastboot_version/Chipset-orlando/FASTBOOT`（间距 = 串长+1）→ cmdline 副本；
  - 孤立 `oem unlock` → Android 资源字符串池（"Fail to set oem unlock."）；
  - 其余成组七连命中 → **exploit 自己的 needle 字符串**（`strdup`+`strtok` 后的 `FASTBOOT\0lock-state\0…`），每次启动地址不同。经验：解读 hit 先按"≥5 个不同 needle 在 0x200 内 = 自命中簇"过滤。
- `bootfail_info` 分区（2MB）：仅旧的 `PC is at:chrdev_open+0x1d4/0x224` crash 记录，无 bootloader 字符串。
- **教训：不要扫 `0xe0000000–0x100000000`**——System RAM 到 0xdfffffff，之后是外设/保留区，扫那段曾导致设备失联（需物理重启）。

## 4. bootloader 日志（9.1.1.110）

- bootloader 日志由 init 在启动 ~32.7s 打进 dmesg（`last_bootloader_log`/`current_bootloader_log`，3410 行）：`tools\work\eng91_recon\fastbootlog_9110.txt`，分类摘要 `fastbootlog_9110_summary.md`。
- 23 个带行号的 preboot/fastboot 函数：`check_boot_mode:1043`、`check_image_state:1099`、`check_unlock_misc_info:1537`、`check_misc_info:1193/1218`、`check_poweronkey_state:1232/1268/1279`、`preboot_init:1855`、`get_poweronlockflag:42/45`、`comm_read_misc_cmd:590` 等。
- **锁状态来源**（BL 线关键）：
  ```
  no_module: do_protected_oeminfo_read: integrity verify!
  SecAPI: data_SHA256: … SUCCEED!   SecAPI: data_hmac_verify: … successfully!
  usbloader: hwdog_certify.lock_state.fb_lock_stat = 1 / user_lock_stat = 0
             check_root_stat = 1 / check_sign_stat = 0 / check_frpopen_stat = 1
  ```
  → `hwdog_certify.lock_state` 读自 oeminfo 的受保护区，前置 SHA256+HMAC 完整性校验；**本地改 oeminfo 锁字段过不了 HMAC**（与 710/970 明文 fastboot 存在 `oeminfo_lock_stat_write`/`cmd_hwdog_certify_get(/_encrypted)`/`build_certify_enc_tlv` 对照；810 EMUI 10.1.0 明文无这些串；9.1 fastboot 是密文）。
- 其它关键行：`hisi_avb: avb_slot_verify_result_ok`、`androidboot.vbmeta.device_state=unlocked`、`load_kernel: kernel load @ 0x00080000 (0x00c5a985 bytes)`、`boot from hhee.`、`----boot time is 13012 ms----`。

## 5. fastboot 命令面（黑盒探测，1.8）

- 进入方式：**`adb reboot bootloader`**（9.1 是 Android 9、无动态分区，没有 fastbootd，`adb reboot fastboot` 只是普通重启）；退出 `fastboot reboot`。
- 只读命令与返回：
  - `oem lock-state info` → FB **UNLOCKED** / USER **LOCKED**
  - `oem get-bootinfo` → `unlocked`
  - `oem check-rootinfo` → status RISK / version v2.0 / current RISK / old SAFE
  - `oem get-build-number` → `SEA-AL00 9.1.1.110(C00E130R1P5log)`
  - `oem get-sn` / `oem get-product-model` → `2GX0119327000432` / `SEA-AL00`
  - `oem get_key_version` → `huawei_key_v1`
  - `oem get_poweronlock_value` → 空；`oem get_poweronlock_info` → **`unlock`**
  - `oem get_socid`（32 hex）/ `oem get_sub_socid` → `sub socid: 2'b00`
  - `oem get_flash_count` / `oem get_nv_count` → `0x00000001`
  - `oem battery_present_check` → `4364mv`
  - `oem getencryptsn` → 10 行 64-hex（每次调用不同）
  - `oem check-image` → `secure image verify fail`
- 无效：`getvar all`、`oem device-info`、`oem frp-state`、`oem read-bootinfo`、`oem get-lockstate`；`oem oeminforead <x>-<n>` → 参数需 `<oem_nv_item 名>-<n>`，970 的 item 表（`KTVendor/SYSTEM_VERSION/SYSTEM_VERSION_B/KTModel/ANDROID_VERSION_B`，反汇编自 970 明文 fastboot）在 9.1 上不认。
- `flash` 能力：命令通（download OKAY），但只认华为签名包格式（见 §2.2）。

## 6. 9.1.1.110 eng 内核 vs 9.1.1.185 包内核

| | .110 工程机内核（原装） | 9.1.1.185 包内 KERNEL |
|---|---|---|
| version 串 | `jenkins@a160907355-RH2288H-V3 … Thu Feb 20 00:35:21 CST 2020` | `android@localhost … Wed Nov 27 12:17:42 CST 2019` |
| boot image cmdline | `… androidboot.selinux=enforcing buildvariant=eng` | `… buildvariant=user` |
| bootloader 追加 | `init=/eng/init eng_system=PARTUUID=… eng_vendor=PARTUUID=…` | 不追加 eng 参数 |
| 效果 | /eng 挂载、eng overlay、adbd root（`u:r:su:s0`） | 无 /eng，adb shell `uid=2000(shell)`，`ro.build.type=user` |

"su/eng layer" 来自 `buildvariant=eng` cmdline + 工程机 `eng_system`/`eng_vendor` 分区 + `init=/eng/init`；换零售 user 内核即失去。JITBreak 在两种内核上都能拿 uid 0（cred 修改与 SELinux bypass 不依赖 eng），上下文分别为 `u:r:su:s0`（eng）与 `u:r:shell:s0`（user）。

## 7. 产物位置

- exploit 与工具（`H:\解锁\Huawei\jitbreak91\`）：`cl_root_91.c`（.110 偏移 + `JITBREAK_POST_CMD`）、`cl_root_91_modtest.c`（MODTEST：SHN_ABS patch + 伪 ksymtab 尝试）、`run2000.c/.c` 启动器、`scan_*.ps1` 块扫描脚本、`chunk_scan*.log`、`cred9*.log`、`hit_*.bin`、`hello.ko`（4.9 测试模块）
- 镜像与备份（`H:\解锁\Huawei\91eng\`）：`kernel_backup_20270102.bin`（kernel 分区逐字节备份，MD5 `3f16ff37…892cd080` = `eng91_kernel.bin`）、`pkg911_kernel.bin`（9.1.1.185 包格式 KERNEL，fastboot 可刷、可救砖）
- 侦察数据（`H:\解锁\Huawei\tools\work\eng91_recon\`）：`config_91110.gz`、`eng91_kernel_decompressed.bin`、`syms_9110.txt`（138,352 符号）、`dmesg_9110.txt`、`fastbootlog_9110.txt` + `fastbootlog_9110_summary.md`、`kernel_9185_image.bin`、`fastboot_9110.bin`、`bootfail_info*.bin`、`hi_138.bin`、`ram_19_20.bin`
- WSL：`~/ksu9/kernel`（defconfig + GCC 4.9 可编出 vmlinux/Image.gz/Module.symvers）、`~/k110.img`、`~/k9185.elf`（vmlinux-to-elf 重建 ELF）、`~/incs`（补齐的头链接）

## 8. 后续方向

- **JITBreak 线完结**：root chain 可用；KernelSU 三路判定不可行。作为日常 root 方案 = 每次开机跑 exploit（in-process su daemon / `JITBREAK_POST_CMD`）。
- **BL 线**：既有结论不变（oem unlock 处理器在 810 代被移除、FBLOCK 需华为签名 slock、COM1.0 需拆机）。可继续的研究：hwdog_certify/SecAPI 签名覆盖缺陷（970 明文 fastboot 已定位 TLV 解析代码 0x21d84–0x223xx，magic `0x02846579`；9.1 代需要明文 fastboot）、TEE/trustfirmware（难度高）。
- 若日后拿到 9.1 代明文 fastboot：优先比对 `oeminfo_lock_stat_write` 与 `data_hmac_verify` 的密钥/覆盖范围。

## 9. 1.6 补完：ROM 侧接口排查收尾（2027-01-02）

2027-01-01 已完成核心项（oeminfo item 0x5f 不存在、防盗窃接口无杠杆、TA 初筛）；本轮补完剩余枚举项，全部只读。

### 9.1 TA → 客户端全映射（20 个 UUID，`grep` 全库反查）

| TA UUID（`/vendor/bin/*.sec`） | 客户端 |
|---|---|
| 32e6a847-… | libdxcc_selftest |
| 335129cd-… | libteec_eid |
| 4382f063-… | libclass_key_ca |
| 4ae7ba51-… | libhuawei_wallet_ca |
| 54ad737b-… | libPanPay |
| 6c8cf255-… / 866d6c6d-… / 868ccafb-… / e00d7df7-… | 无专属 CA 库（仅 libcutils 引用） |
| 859703f3-… | libVoiceIdCA |
| 86310d18-… | libhwkeymaster_ca |
| 883890ba-… | libfidoca |
| 993e26b8-… | libteeclientjni |
| 9b17660b-… | libtrustzone_key_manager |
| a3d05777-… | libstorekeybox |
| b4b71581-… | **libAntiTheftCA**（防盗窃 TA，对应 libBootloaderOeminfo 的 HAL） |
| c30917f8-… | libtcis_ca |
| d77c4d60-… | libcamera_algo |
| e8014913-… | libFaceDetectCA / libFaceIDCA / libFaceIRCA |
| fd1bbfb2-… | lib_fpc_tac_shared（指纹） |

另有 5 个指纹 TA 包（`fpkit_egis_525/713`、`fpkit_fpc_1023/1291/1511`）。**全部为业务 TA，无 secboot/fastboot 解密相关**——"TEE oracle 仅 bootloader 可见"结论维持。

### 9.2 /eng 与服务面

`/eng` 内容极少：`init`（ELF，system/core/init 改版，2.4MB）、`system/bin/adbd`（1.8MB）、`system/etc/prop.default`、`system/etc/selinux/`（policy 文件集），**无 oeminfo 调试工具**。`lshal`（294 行）/`service list`（211 行）确认 `IHuaweiAntiTheft` 与 `ILibteecGlobal/default` 均已注册，无其它 oeminfo/锁相关服务。`/vendor/bin/oeminfo_gamma` 存在但只是 LCD gamma 校准工具（读写 `OEMINFO_GAMMA_DATA` item + fb0 gamma sysfs），与锁无关。`libteec-2.0` 与 `teecd` 服务 running。

### 9.3 oeminfo item 目录表（首遍结构化解析，来自 `91eng\eng91_oeminfo.bin`）

- item 目录在分区偏移 **0xb240** 起，每记录 32 字节：`{u32 id, u32 flag, char name[16], u32 timestamp, u32 pad}`；整表在 **+0x3000000（48MB）处有镜像副本**（对应 `rmt_oeminfo` 的 main/sub 双区设计）。
- 已见 item：`usb-debug(0x1, timestamp=当日)`、`verifyboot(0x200)`、`key-files(0x202)`、`verified-state(0x203)`、`eima(0x280)`、`root-prop(0x300)`、`fblock(0x302)`、`userlock(0x303)`、`check-su(0x304)`、`sysrw(0x305)`、`setids/kcode/kcode-syscall/se-enforcing/se-hook/root-procs(0x380–0x385)`——均为内核 root-scan / HW 安全相关 item。
- **表中无 0x5f/95（防盗窃锁）**，与"item 不存在"实测一致；`userlock(0x303)` 在表中，但其数据内容由 bootloader HMAC 校验（§4），写它无意义。
- item 数据本体不在目录页（按 id 存放于分区其它位置，未继续解析——结论已闭合）。

### 9.4 结论

1.6 关闭：ROM 侧（Android）不存在可用的锁状态杠杆——0x5f 缺失、TA 面无 secboot/fastboot 相关 TA、`oeminfo_gamma` 无关；且即便能写 oeminfo，bootloader 的 HMAC 校验（§4）也会拒绝。锁状态只能由持有 HMAC 密钥的安全世界/bootloader 侧写入。
