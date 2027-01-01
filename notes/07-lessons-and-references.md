# 经验教训与参考资料

## 经验教训

以下结论都经过实测验证，其中多数是先做错了、后来才被推翻的。按主题分类列出。

### 分析方法

- **内核配置以设备二进制中嵌入的 IKCONFIG 为准。** 设备的 `/proc/config.gz` 可读，而早先参考的 `config_target_2023-04` 与之有 5 处实质冲突（`CONFIG_DEBUG_SPINLOCK`、`CONFIG_HW_BINDER_SCHED`、`CONFIG_MPTCP`、`CONFIG_SCHEDSTATS`、`CONFIG_HW_VIP_SEMAPHORE`）。搜索配置项之前先确认它在 4.14 中的名称，例如栈保护在 4.14 中叫 `CONFIG_CC_STACKPROTECTOR`，用 `CONFIG_STACKPROTECTOR` 搜索会得出"没有栈保护"的错误结论。
- **"进程存活"和"进程崩溃"不能作为定位覆盖点的判据。** 早期曾认为把某个字段写成 0 可以避免崩溃，后来发现三种不同的取值都崩溃在同一地址，说明数据根本没有落到预期的位置。判断依据应当是一个可以解释的崩溃地址和精确的偏移。
- **"读不到"不等于"检查过且没有问题"。** 对 `/sys` 的扫描曾被认为是干净的，实际上 SELinux 封锁了目录遍历，`find` 返回了 0 个文件。
- **跨机型的符号地址不能移植。** 两个同代机型有 150,336 个共同符号，其中只有 2 个偏移相同，中位偏差约 452 KB。

### 内核利用

- **rt_mutex 走查不是随机行为。** GhostLock 的公开注释称"走查是随机的"，实际上是因为填充的 `prio` 值（0x100）与 `task->prio` 可能相等，内核在读取 `waiter->lock` 之前就提前返回。把 `prio` 设为 0x7fffffff 后走查稳定触发。
- **`vmemmap` 的基址参与 KASLR。** `vmemmap` 通过 `memstart_addr` 计算，而后者每次启动随机变化，所以跨重启扫描页结构无法收敛；并且探测未映射地址会 panic 并重启，使已获得的信息作废。
- **`rb_leftmost` 为 0 时 `BUG_ON` 会解引用空指针**，不会安全返回。
- **EMUI 9.1 时代的 bootloader 镜像同样是加密的**，更换旧固件不能得到明文的 bootloader 代码。
- **公开利用依赖的能力要在本机逐项确认。** MRX-W09 方案依赖 `perf_event_open` 和 `/proc/kcore`，本机两者都没有，直接移植必然失败。
- **物理内存中存在未映射的空洞**（0xE0000000 到 0xFFFFFFFF），访问会导致 panic。任意物理读写只应在已确认的范围内操作，获得 root 后不要再继续扫描。
- **同一映射窗口中的指针会互相覆盖**，使用时一次只保留一个。

### Bootloader 与分区

- **受保护分区的 `dd` 备份无法用于恢复。** bootloader 校验镜像签名，只有 `UPDATE.APP` 中与设备匹配的原始镜像能够通过校验。恢复设备应准备官方固件包，而不是依赖分区备份。
- **不要用 root 向 `fastboot`、`vbmeta` 等分区写入非官方镜像**，写入后设备无法启动。
- **版本回滚检查位于引导链最底层**，recovery 分区同样不允许写入更旧的镜像。
- **降级到 EMUI 9.1 在本机实测无法启动（2026-12-31）**：临时 FB 解锁 + Full OTA 直刷 9.1 ptable/完整包/工程机 VRL 对后设备黑屏、无 eRecovery/fastboot；随后通过 COM1.0 + 完整 2.0.291 包 + 原厂 VRL 对恢复。根因未定位。此前关于"熔断设备降级后 USB 2.0/快充/fastboot 失效"的说法只是推测，未得到验证（9.1 没有启动到可观察 USB 的阶段）。详见 [appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md](appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md)。
- **810 的 fastboot 构建不含 `oem unlock` 处理器**（2027-01-01 对 Kirin-Tool loader 的分析）：`oem unlock`/`flashing unlock` 字符串仅存在于权限白名单，无 name→handler 配对项；oem 子命令分发器未匹配即返回 `FAILinvalid command`。710 的 fastboot 含华为原厂 `usr_fastboot_unlock`，而 Kirin-Tool 的 loader 将 `isec_userlock_check` 头两条指令改为 `mov w0,#0; ret` 使校验恒通过（符号表大小仍为 0x294），故任意 16 位码均可解锁（其发送 16 个 `U`）。970 的 loader 中同一函数未打桩，无 `Kirin-Tool` 字样。解锁 810 需要含解锁处理器且能通过验签的 factory/eng fastboot，公开渠道暂无。详见 [appendix/2027-01-01-kirin-loader-unlock-analysis.md](appendix/2027-01-01-kirin-loader-unlock-analysis.md)。
- **nvme 的 FBLOCK 与 FB 解锁状态相关**：零售机 2.0.291 `FBLOCK=1`，工程机 9.1.1.110 `FBLOCK=0`（与其 `bootlock=unlocked` 一致）。在工程机上将 `USRKEY` 写为 `SHA256(code)`（重算 CRC）后 `oem unlock` 仍返回 `invalid command`、系统仍正常启动——9.1.1.110 的 `USRKEY`/`WVLOCK` 属遗留字段（与"970 起校验走 oeminfo HWSB/RSA"一致）。
- **EMUI 9.1 无 fastbootd**：`adb reboot fastboot` 会回到系统（9.1 无动态分区/super）；进 bootloader 的 fastboot 用 `adb reboot bootloader`。
- **较新的系统在重启或升级后会把 bootloader 锁恢复为锁定状态**，在旧系统上取得的解锁状态不能延续到新系统。

### COM1.0 加载链

- 熔断机上进入 COM1.0 需要带 10k 电阻的工程线，连接顺序为：先短接测试点，再接手机，最后接电脑。
- 发送 null 之后必须接回电池，否则 xloader 会停在电池检测阶段。
- null 完成后必须做一次物理拔插，仅重新打开串口无效；重新连接前要再次短接测试点。
- 串口写入要分块（每次 64 字节），并且不要设置 DTR/RTS。
- **屏幕显示 `PHONE Unlocked`（猫图 + 仓库链接）是 board fastboot 正常运行的表现**；2026-12-31 的 EMUI 9.1 失败状态下屏幕全程黑屏，但加载器实际在运行（USB 插入音、`fastboot devices` 可见、刷写 OKAY）。黑屏发生在 9.1 重分区之后，原因未查明。屏幕不亮时以电脑端的 USB 枚举与命令应答为准。
- **上传全部 ACK / `ALL_UPLOADED` 不等于 board fastboot 已运行或 fastboot 可用。** 2026-12-31 电池松动期间多次"全部上传成功"但始终没有 `fastboot devices`；电池接牢并重新进入干净 COM1.0 后一次成功。排查顺序应优先检查电池与连接。
- **用过其他加载工具后必须重新断电、重进 COM1.0**，否则原加载脚本会停在 xloader 数据帧（设备不在干净的 BootROM 状态）。
- HUT（Huawei-Unlock-Tool）等现有公开方案的 Kirin 加载流程，都没有考虑熔断机上 null 之后需要物理拔插一次这一步，本机实测上传完也未见 fastboot；即使连上，HUT 也会调用 `HISI.UnlockFBLOCK()` 写 nvme `FBLOCK=1`，不要让它走到那一步。

### late-load 模块

- exploit 进程 `xqroot` 的页表带有无效 PTE，不能让它 fork 或退出：不要运行 `xqsu`，不要结束该进程。
- 向 HKIP 保护的 `.rodata` 写入前要先通过 HVC 取消保护，写完后重新注册。
- `add_key` 和 `finit_module` 必须在 exploit 进程仍持有 `cap_effective` 的阶段完成。
- **SukiSU 管理器显示"未安装"时先查动态管理器注册**：恢复出厂/重启后 `ksud manager list` 可能是 `enabled: false`。需要 `ksud manager add <包名> <证书 DER 字节数> <证书 SHA-256>` + `ksud manager set-enabled true`（本机管理器为 `com.sukisu.nova`，835 字节，`9c537bc759003ca6fdeabcd507caf09ec4bd0c5bdbc9faa36eb747215aa21847`）。注册只在内核内存中，重启 + 重新提权后需重做；JITBreak 应用 v0.1.4 会在提权成功后自动注册。

### SELinux 策略编辑（route1）

- **prmem 只读内存既不能写也不能扩。** HKIP 把 SELinux 策略放进 `set_memory_ro` 保护的 prmem 池：直接改写现有策略结构会 Oops，`set_memory_rw()` 返回 `-EINVAL`，`__change_prmem_common()` 假成功，运行时 free pages 为 0 使内核自己的分配函数全部失败，策略重载返回 `-ENOMEM`。唯一可行的是写时复制：深拷贝到 kmalloc 后替换 policydb 指针。
- **抄内核哈希函数要抄完整。** 自实现的 avtab 哈希漏了 finalization 步骤，规则进了错误的桶，所有 allow 规则静默失效（permissive 位正常生效，极具迷惑性）。
- **`kallsyms` 找到的策略节点同样在只读内存里。** 对已存在的 avtab 节点就地改 `datum` 会 Oops；必须新建 kmalloc 节点复制 datum 再插入。
- **模块经函数指针调内核函数要过 CFI。** `__arm64_sys_close` 等 shim 和 `ksu_syscall_call` 需要 `__nocfi`；`__flush_dcache_area` 用内联 `dc civac` 替代间接调用。违规表现是 HISEC 报 `CFI failure` 后 blackbox 重启，不是模块加载失败。
- **接口夺取必须与策略编辑配合才能真正生效。** 路线 3 只维护模块内的模拟位时，`setenforce 0` 只改变 `getenforce` 的输出，不会改变 AVC 判定；让 `setenforce 0` 调用路线 1 的 COW permissive 接口后，permissive 才真正生效。恢复时应还原进入 permissive 前的快照，而不是清空整个 `permissive_map`，否则会丢掉路线 1 原有的 permissive 域。
- **Huawei 4.14 的 `alloc_file_pseudo()` 接收 `fmode_t` 而不是 `O_*` 标志。** 同内核的 `drivers/dma-buf/dma-buf.c` 按 `OPEN_FMODE(flags)` 传参。SukiSU 的文件描述符 wrapper 在 5.16 以下的兼容路径上按 mainline 的习惯传入 `flags & (O_ACCMODE | O_NONBLOCK)`，导致以 `O_RDWR` 打开的终端被包装成只写文件描述符；`ksud` 用它替换交互式 `su` 的 0、1、2 号 fd 后，shell 读取标准输入得到 `EBADF` 并立即退出。修复方式是传入 `OPEN_FMODE(flags)` 并设置 `file->f_flags`。

## 参考资料

- CVE-2023-6241：[GHSL-2023-224](https://securitylab.github.com/advisories/GHSL-2023-224_Arm_Mali/)、[上游修复](https://android.googlesource.com/kernel/google-modules/gpu/+/3b9d05436064ad14aa01f73d42e1c7408ab8b6b4%5E%21/)、[原始 exploit](https://github.com/github/securitylab/tree/main/SecurityExploits/Android/Mali/CVE_2023_6241)
- Dirty Pagetable：[STAR Labs，2025-05](https://starlabs.sg/blog/2025/05-gone-in-5-seconds-how-warn_on-stole-10-minutes/)
- 华为设备提权参考：[felix021/ghostlock](https://github.com/felix021/ghostlock)、[llccd/temproot-huawei](https://github.com/llccd/temproot-huawei)
- KernelSU：[SukiSU-Nova](https://github.com/SukiSU-Ultra/SukiSU-Nova)（模块源码在 `root/kernel/sukisu.tar.gz`）
- LSPosed 在 Maple runtime（HarmonyOS）上不可用的相关现象与排查思路为本研究实测结论，未找到公开的对应 issue 可引用。
- BootROM 分析：[TASZK，Kirin 990 BootROM patch](https://labs.taszk.io/articles/post/huawei_kirin990_bootrom_patch/)、[Natsume，Kirin BootROM 及 USB 下载模式](https://blog.natsume324.top/archives/kirin-bootrom-usb-download-mode)
- COM1.0 工具：[Kirin-Tool](https://github.com/kethily-daniel/Kirin-Tool)、[PotatoNV](https://github.com/mashed-potatoes/PotatoNV)、[Huawei-Unlock-Tool](https://github.com/werasik2aa/Huawei-Unlock-Tool)（仅适用于 EMUI 8/9）
- 固件：[Huawei Firm Finder](https://professorjtj.github.io/v2/)、[HiSuite Proxy](https://github.com/ProfessorJTJ/HiSuite-Proxy)
- 降级与解锁流程参考：[知乎，《借助HiSuite Proxy与Kirin-Tools，实现华为麒麟设备系统降级、无解锁码解锁BL并刷入GSI安卓镜像》](https://zhuanlan.zhihu.com/p/2093827976853041468)
- 固件解密/加载器：[TASZK US-21 "How To Tame Your Unicorn"](https://raw.githubusercontent.com/TaszkSecLabs/presentations/main/US-21-Komaromy-How-To-Tame-Your-Unicorn.pdf)（xloader 可解密固件；≤970 可从 EFUSE 区域 dump AES 密钥，≥980 只能把设备当解密 oracle）、[commonriskpro/Hisi970-Xloader-RE](https://github.com/commonriskpro/Hisi970-Xloader-RE)（用已解密的 xloader 解密盘上 fastboot 并读出的研究）、[map220v/kirin710_bootrom_exploit](https://github.com/map220v/kirin710_bootrom_exploit)、[yc580/huawie-Hisi-nvme-toolkit](https://github.com/yc580/huawie-Hisi-nvme-toolkit)（HisiNve-Py，离线 nvme.img 读写）

上述文章类参考资料的离线存档（HTML 与 Markdown，含图片）见 [archived/README.md](../archived/README.md)；路线 3 源码、Zygisk 探针与路线 1 规则集开发中间版本等本机实验产物也已归档到同一目录。

## 产物索引

| 内容 | 位置 |
|---|---|
| 提权 exploit 源码与二进制 | `root/exploit/cl_root.c`、`root/exploit/cl_root` |
| 一键临时 root 脚本 | `get-root.ps1` |
| 循环加载脚本 | `root/exploit/deploy_ksu3.ps1`、`root/exploit/run_sf.ps1` |
| 签名后的内核模块与签名材料 | `root/ksu/modsign/` |
| ksud | `root/ksu/ksud-aarch64` |
| 管理器安装包与截图 | `root/manager/`、`root/screenshots/` |
| 4.14 适配代码 | `root/kernel/patch-4.14/` |
| 基础模块（无 SELinux 扩展） | `root/ksu/modsign/kernelsu_signed.ko`（5,360,850 字节，SHA256 `1EB20B15F14FB95D19C75F182E2506CDC0D230CE6950FE147135DEBF3061AD30`） |
| SELinux 策略编辑模块（不含 `setenforce` 控制） | `root/ksu/modsign/kernelsu_signed_selinux_policy.ko`（5,443,354 字节，SHA256 `0F65D059905C9A34EB45C0F6F5CFF7D17A1E2C6F27004FC0621BB4AEC48158B5`；源码：`root/kernel/patch-4.14/` 的 `sepolicy_cow414.c`、`rules414.c`、`shims414.c.fixed`、`file_wrapper_414.patch`，不包含 `enforce_hijack.c/h`） |
| 完整模块（默认） | `root/ksu/modsign/kernelsu_signed_selinux.ko`（5,515,698 字节，SHA256 `EA3A934547050B8313EB0446DEB08E6322101E6B2844EB7E60DF9320E3A37ECB`，含 Vector 适配规则；源码：`root/kernel/patch-4.14/` 的 `sepolicy_cow414.c`、`rules414.c`、`enforce_hijack.c/h`、`setenforce_apply.py`、`shims414.c.fixed`、`file_wrapper_414.patch`） |
| SELinux 策略编辑与 setenforce 控制笔记 | `notes/08-selinux-policy-edit.md`（原始记录见 `notes/appendix/2026-12-26-to-27-route1-selinux-work-log.md`） |
| Vector 适配补丁、模块与管理器 | `root/vector/`，说明见 `notes/09-vector-adaptation.md` |
| 内核源码压缩包 | 不随仓库；百度网盘 Huawei-ROM（链接见 [04-bootloader-unlock.md](04-bootloader-unlock.md) 的"降级包存档"） |
| exploit 运行日志 | `root/logs/` |
| COM1.0 工具、驱动与照片 | `savior/` |
| 原始研究记录 | `notes/appendix/` |
| Zygisk 注入探针源码 | `archived/zygprobe/` |
| 路线 1 规则集开发中间版本 | `archived/route1-rules-history/` |
