# Bootloader 解锁研究

本文汇总在 SEA-AL00 上尝试过的全部解锁与降级路径，以及通过分区 dump 对锁机制所做的分析。直接解锁（`oem unlock`、华为私钥签名、写入分区）的路径全部不可行；降级在 recovery 路径上被 `vrl` 拒绝。最后一条组合路径——利用 COM1.0 的临时 FB 解锁直接刷入 EMUI 9.1——已于 2026-12-31 实测：刷完后设备黑屏、无 eRecovery/fastboot，**降级法基本被否决**（详见"EMUI 9.1 直刷实测"一节）。

## 锁的状态

设备启动参数中有 `bootlock=locked userlock=locked verifiedbootstate=green flash.locked=1`。bootloader 的锁分为两层：

- **FB Lock**（fastboot 锁）：控制 fastboot 下能否刷写分区。
- **USER Lock**（用户锁）：即通常所说的 bootloader 锁，控制系统能否启动未签名的启动镜像。

在通过 COM1.0 加载的 board fastboot 中，`oem lock-state info` 显示 `FB LockState: UNLOCKED` 和 `USER LockState: LOCKED`。这里的 FB 解锁是 RAM 中 board fastboot 的临时状态，重启后失效；`oem get-bootinfo` 返回的 `unlocked` 只反映 FB Lock，容易造成误解。

## 尝试过的解锁路径

| 路径 | 结果 |
|---|---|
| `fastboot oem unlock <code>` / `flashing unlock` | `FAILED (remote: 'invalid command')`，stock fastboot 和 board fastboot 都是如此 |
| Kirin-Tool 的 Unlock Bootloader 功能 | 该功能只对 Kirin 710、970、980、990 开放，810 不在支持列表内；其实现也只是发送 `oem unlock`。工具源码见 [kethily-daniel/Kirin-Tool](https://github.com/kethily-daniel/Kirin-Tool) |
| `oem poweronlock_unlock` | 返回 OKAY，但锁状态不变 |
| `oem hwdog certify enc begin` | 返回 FBLOCK 标记和一段十六进制 token；后续需要用华为私钥对 token 签名生成 `slock` 并通过 `flash:slock` 写入，私钥不在设备上 |
| 用 root 和 `dd` 直接写入 fastboot 分区 | 设备无法开机，通过 COM1.0 恢复，见 [03-com10-rescue.md](03-com10-rescue.md) |
| [Huawei-Unlock-Tool](https://github.com/werasik2aa/Huawei-Unlock-Tool)（werasik2aa）的解锁流程 | 依赖 EMUI 8/9 的 fastboot 命令，在本机的 board fastboot 中不存在，见下文 |
| 降级到 EMUI 9.1 后使用旧工具 | 未到达：2026-12-31 直刷 EMUI 9.1 后黑屏、无法启动，见下文 |

board fastboot 中可用的 OEM 命令包括 `oem ktoolver`（返回 `Kirin-Tool verify OK`）、`oem get-sn`、`oem get-product-model`、`oem get-build-number`、`oem get_key_version`（`huawei_key_v1`）、`oem oeminforead <name>` 和 `oem check-rootinfo`。stock fastboot 的 OEM 命令集则被大幅裁减。

### Huawei-Unlock-Tool 的流程为何不适用

该工具（[werasik2aa/Huawei-Unlock-Tool](https://github.com/werasik2aa/Huawei-Unlock-Tool)）的 README 要求设备运行 EMUI 8 或 9。阅读其源码后可以确认这个要求与 root 无关，工具本身也不需要 root。它的 Kirin 解锁流程是：通过 IDT/VCOM 把 bootloader 包加载到 RAM 并进入 board fastboot，然后依次尝试三种方式解除 FB Lock：发送 `getvar:nve:FBLOCK@` 加 1 字节写 nvme；发送 `oem hwdog certify set 1`；发送 `oem backdoor set 1`。之后再用 `getvar:nve:WVLOCK@` 和 `getvar:nve:USRKEY@` 写入解锁码。

这三种方式针对的都是 EMUI 8/9 时代的 bootloader 行为。在本机的 board fastboot 镜像中搜索字符串，`backdoor` 不存在，成功写入 nvme 时应答的 `set nv ok` 也不存在；`oem hwdog certify set` 虽然存在，但需要与 `slock` 配合。即使写入 nvme 成功，当前系统（HarmonyOS 2.0）的 bootloader 也不再读取 nvme 中的 WVLOCK 和 USRKEY，而是使用 `oeminfo` 中的密钥和 RSA 校验。因此有 root 也无法让这套流程生效。

### Kirin-Tools 刷旧固件保持解锁的方案

一篇知乎文章（[《借助HiSuite Proxy与Kirin-Tools，实现华为麒麟设备系统降级、无解锁码解锁BL并刷入GSI安卓镜像》](https://zhuanlan.zhihu.com/p/2093827976853041468)，作者 flanto）描述了另一种做法：先在 COM1.0 中用 Kirin-Tools 解锁 fastboot，然后立即用这个临时解锁的 fastboot 执行 Full OTA Flash 刷入 EMUI 9.1 固件，刷完后进入 eRecovery 恢复出厂设置。作者认为较新的系统会在重启时把锁恢复为锁定状态，而旧系统不会，因此解锁状态可以在旧系统上保持。作者的设备是 Mate 10 Pro（Kirin 970）。

这个方案已于 2026-12-31 在 810 上实测（见下文"EMUI 9.1 直刷实测"）：临时 FB 解锁后直刷 EMUI 9.1 可以写到结束，但设备随后黑屏、无法进入 eRecovery/fastboot，该方案在本机失败。它与本研究更早排除的 recovery 路径的区别在于：降级由 fastboot 直接写入分区，确实绕开了 dload 和 HiSuite Proxy 被 `vrl` 拒绝的那道 recovery 侧版本检查。作者是 Mate 10 Pro（Kirin 970），其前提（刷完能进 eRecovery 恢复出厂并保持解锁）在本机没有实现。

## 降级相关的尝试与限制

| 方式 | 结果 |
|---|---|
| dload 强刷 EMUI 9.1.1.185 | 提示"升级包版本号信息校验失败"；签名、型号和包完整性检查都已通过，只在版本比较处被拒绝 |
| HiSuite Proxy v3.0 + HiSuite 10.x | 卡在"刷入 Recovery"被拒绝 |
| HiSuite 官方回滚 | 只能回到 102.0.0.291 |

三次尝试失败后设备都保持 `verifiedbootstate=green` 和分区完整性为 2，没有留下不一致状态。HiSuite 的流程是先替换 recovery 分区再由新 recovery 刷写系统，recovery 镜像被拒绝说明版本检查位于引导链的最底层。

另外两个与降级相关的限制来自 eFuse。本机 eFuse 已熔断，而 Kirin 980 之后的机型在 2021 年 7 月的更新中改变了 USB PHY 的电源控制逻辑：BootROM 和 xloader 在检测到熔断后会设置 VREGBYPASS，新固件中有对应的恢复代码，旧固件没有。因此曾推测：把已熔断的设备降到旧版本后，COM1.0 只能依靠工程线枚举，USB 2.0、快充和 fastboot 连接可能失效，除非该旧版本存在包含新驱动的后编译内核。**这一推测在本机未得到验证**：2026-12-31 的 EMUI 9.1 实测甚至没有启动到可观察 USB 行为的阶段（见下文）。

## EMUI 9.1 直刷实测（2026-12-31，失败）

上面这些结论曾留下一条未验证的组合路径：通过 COM1.0 进入 board fastboot（临时 FB 解锁）→ Full OTA 直刷 EMUI 9.1（绕开 recovery 侧的 `vrl` 检查）→ eRecovery 恢复出厂 → 启动到 EMUI 9.1 →（如需）移植 HarmonyOS 的 USB 驱动。2026-12-31 在本机做了实测。

做法：

1. `fastboot flash ptable` 写 9.1 ptable（73 分区，无 `super`）+ 9.1 Base/Cust/Preload（44 条 / 5,581,990,212 B，全部 OKAY）。
2. 9.1 包不含 `vrl` / `vrl_backup`，另写工程机 9.1.1.110 的 VRL 对（`eng91_vrl.bin` / `eng91_vrl_backup.bin`，各 512 KB，SHA256 `9921ab20…3de0`，两者相同），也是 Writing OKAY。
3. 之后按计划应重启并进 eRecovery；但最终写入与观察到黑屏之间没有可见的 `fastboot reboot` 调用，重启事件本身未经日志确认。

结果：**屏幕全黑，音量上/下 + 电源无反应，没有 eRecovery，也没有 fastboot 枚举。** 设备没有启动到 EMUI 9.1，也没有留下任何 9.1 侧的可观察状态。**降级法在本机基本被否决。**

失败原因未定位，以下只是候选，不能当作结论：VRL/防回滚、旧 bootloader 与熔断机的兼容性、新旧分区布局的差异等。此前推测的"VREGBYPASS 导致 USB 失效"在本机没有得到验证——设备根本没有启动到可以观察 USB 的阶段。

恢复：电池接牢后，通过 COM1.0 重新加载 board fastboot → 换普通线 → 用 `fullota_flash.py --flash` 刷完整 2.0.291（49 条 / 6,493,276,104 B，全部 rc=0）→ 写回原厂 2.0.291 的 `vrl` / `vrl_backup`（SHA256 `ada61b7b…cf1ff`）→ eRecovery 清理 → 正常启动。验证：`SEA-AL00 2.0.0.291(C00E230R6P3)`、`verifiedbootstate=green`、`flash.locked=1`。过程见 [03-com10-rescue.md](03-com10-rescue.md) 与 [appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md](appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md)。

附带结论：临时 FB 解锁确实能绕开 recovery 侧的 `vrl` 检查、把 9.1 写入 flash，但"写入成功"不等于"能启动"；即使这步能启动，原计划中后续的 nvme 解锁与 USB 驱动移植也都还没到可以验证的阶段，研究在此停止。

## Kirin 710 与 810 的 fastboot 解锁路径（2027-01-01 分析）

对 Kirin-Tool 的 710/810 loader 解开对比（`.ktl` 为其自有第三方容器，载荷为明文 AArch64；原厂 secure image 的解密由社区完成，具体方法尚不清楚），得到 810 无法解锁的直接原因：

- **710 保留华为原厂的解锁处理器**：命令表中 `oem unlock` / `flashing unlock` → `usr_fastboot_unlock`（检查状态 → `isec_userlock_check` 校验解锁码 → `oeminfo_lock_stat_write` 写锁状态 → `comm_write_misc_msg(6)` → `reboot_factory`），`oem relock` → `usr_fastboot_relock`。
- **Kirin-Tool 的 710 loader 带有补丁**：`isec_userlock_check` 符号大小为 0x294，函数头两条指令实际被改为 `mov w0,#0; ret`，使解锁码校验恒通过——因此其发送的 `UUUU…`（16 个 `U`）同样可通过。屏幕 banner 亦被改为 `Kirin-Tool`。970 的 loader 中同一函数未打桩，也无 `Kirin-Tool` 字样。
- **810 无解锁处理器**：`oem unlock`/`flashing unlock` 仅存在于权限白名单数组中，无 name→handler 配对项；oem 分发器的子命令表（15 + 26 项）同样不含 unlock，未匹配即返回 `FAILinvalid command`。解锁流程字符串（`already fastboot unlocked`、`check password failed`、`userlock_hamc`、`oeminfo_lock_stat_write` 等）在 810 中计数均为 0。锁状态权限检查函数仍存在（对应 710 的 `fastboot_cmd_lock_state_chk`），但白名单含其名字而分发器无 handler，结果仍是 invalid command。
- 对照 Kirin-Tool 的 UI：`UpdateSecurityUI` 仅对 hisi710/970/980/990 显示 Unlock Bootloader，810 不显示；其解锁方式为"先加载 RAM fastboot，再发送 `oem unlock UUUUUUUUUUUUUUUU`"。

结论：810 并非"锁状态不允许"，而是该 fastboot 构建不含解锁处理器；解锁 810 需要一份仍含 `usr_fastboot_unlock`、且能通过芯片验签加载的 fastboot（工厂/工程版本），公开渠道暂无。细节见 [appendix/2027-01-01-kirin-loader-unlock-analysis.md](appendix/2027-01-01-kirin-loader-unlock-analysis.md)。

## 降级包存档

考虑到华为可能修补降级通道（例如停止对旧版本包的校验放行、下架固件下载源），或者固件下载站点失效，已将研究中用到的降级包存档到百度网盘：

> **Huawei-ROM**（百度网盘分享）  
> 链接：<https://pan.baidu.com/s/5U-t9G8jFLkNu7kT4p0J-cQ>

如果这个链接被神秘力量拿下，请在本仓库提交 issue 告知，以便重新分享。

存档内容包括本研究使用的 HarmonyOS 2.0.291 组合包（dload 包与零售全量包，`vrl` 版本下限对应的官方回滚目标），以及供降级解锁研究使用的 EMUI 9.1 包（`SEA-AL00` 的 9.1.1.185 等）。这些包的镜像格式和 `UPDATE.APP` 条目结构见 [appendix/2026-11-13-fastboot-static-analysis.md](appendix/2026-11-13-fastboot-static-analysis.md)。

同一下载链接还存档了因过大无法一并上传的 HarmonyOS 内核源码压缩包 `SEA_AL00_02_HM_opensource-kernel-4.14.116.tar.gz`（SHA256 `4bbc5b6f7a2323f9ab71be99aed19b91587ba9e1151d3a093a0a3945b6b25401`），供重新构建 `kernelsu.ko` 使用；仓库中只保留 4.14 适配代码与 SukiSU 源码 tar。

需要说明这一降级方式的前提与风险。HiSuite 的回滚流程需要华为服务器下发版本对照表并放行旧版本包的校验，设备侧软件没有主动阻止旧版本的能力；因此只要系统没有更新、也没有接收过华为下发的签名热补丁，通过华为手机助手（国际版）就能完成降级。反过来说，华为完全可以通过向存量设备下发签名热补丁的方式，在设备侧增加对降级的拒绝逻辑，使存量设备也失去这条通道——这与它此前通过更新收紧 COM1.0、`oem unlock` 的做法是同一思路。本机实测中 HiSuite 官方回滚只能到 102.0.0.291，这个限制来自服务器端的版本支持范围；如果服务器端策略将来进一步收紧，存档的本地包配合 HiSuite Proxy 仍可绕过在线校验继续降级，这也是存档它们的意义所在。（2026-12-31 更新：本机直刷 EMUI 9.1 失败、已恢复 2.0.291，降级法基本被否决；存档转为研究/回滚用途。）

在不更换内核的前提下，理论上也可以为 SEA-AL00 适配 LineageOS：内核部分使用华为开源的 4.14.116 源码树（本仓库 `root/kernel/` 已包含），vendor 使用设备上的 HarmonyOS 2.0 固件。难点在华为的私有 HAL（相机、RIL、指纹、传感器等）与 GSI 的兼容性，需要逐个 HAL 做适配。这项工作本次没有开展，但没有原理上的障碍，如果后续有时间和精力，可以基于本仓库的内核源码与 exploit 成果继续。

需要注意的是，按此前推测（在本机未验证），这条路线可能有一个额外前提：HarmonyOS 2.0 内核中处理 VREGBYPASS 的 USB 驱动代码要一并带入 LineageOS 的内核里，否则 USB 2.0、快充和 fastboot 连接可能像旧固件那样失效（见"降级相关的尝试与限制"一节）。SEA-AL00 的官方内核就是 HarmonyOS 2.0 的 4.14.116，驱动代码现成，编内核时保留即可，真正的工作量仍在 HAL 适配上。

另外，如果 BL 处于解锁状态，boot 分区就不再受 AVB 强制校验的约束，可以用 Magisk 之类的方案 patch 内核镜像：修改内核中处理 VREGBYPASS 的逻辑，尝试让它在熔断机上不再关闭 USB PHY（这一机制本身在本机尚未验证）；fastboot 阶段的行为如果同样受此控制，也可能在 patch 范围内恢复。也就是说，"解锁 + patch 内核"这条组合在理论上可能同时完成降级路线里第 4 步要做的驱动修复，而不需要完整地回移植驱动代码。这也是临时解锁与永久解锁在结果上的一个实质差别：解锁后，内核镜像变得可修改，很多此前只能靠换固件解决的问题都多了一条 patch 的路径。

## 锁状态的存放位置

在获得 root 之后，对设备上的 25 个相关分区做了完整 dump（约 302 MB），并与两周前的备份对比。`bl2`、`trustfirmware`、`teeos`、`vrl`、`vrl_backup`、`certification`、`misc`、`bootfail_info` 没有变化；`fastboot`、`oeminfo` 和 `nvme` 有变化，但 `nvme` 的变化只涉及 RTC、电池和温度记录。

### nvme 中的旧项目

`nvme` 中仍保留 FBLOCK、WVLOCK、USRKEY 三个 NV 项目，每个项目有多份副本。零售机 2.0.291 的 FBLOCK（NV 索引 0x138）值为 1（锁定），工程机 9.1.1.110 为 0（与其 `bootlock=unlocked` 一致）；WVLOCK 和 USRKEY（索引 0x13b）两台均为 `0x55` 占位。这些项目在 EMUI 8/9 时代用于存放解锁状态。

这一设计带有历史包袱。在 EMUI 8/9 时代，`oem unlock <code>` 的解锁流程会把用户持有的 16 位解锁码写入 WVLOCK/USRKEY，解锁状态由这对值承载。从 Kirin 970 起校验改走 `oeminfo` 的 HWSB/RSA，到了 HarmonyOS 2.0 时代，nvme 中的这对值仅剩 `0x55` 占位——即在系统升级过程中，原本记录解锁码的 NV 数据已被新固件覆盖，当年的解锁码大概率无法找回。

不过与 `fastboot` 等受签名保护的分区不同，nvme 没有已知的分区级签名校验，root 下可对其写入任意内容。2027-01-01 在工程机 9.1.1.110 上执行了该实验：先备份 nvme（SHA256 `e900fcac…db3a08`），将 `USRKEY` 写为 `SHA256("1145141919810398")`（7 个活动块各 36 字节，重算 CRC，verify 通过；FBLOCK、WVLOCK 未动），dd 写回并回读校验；`adb reboot bootloader` 后 `oem unlock 1145141919810398` **仍返回 `invalid command`**，lock-state 不变；随后系统正常启动（说明启动链不校验 USRKEY）。已 dd 还原原始 nvme。据此，9.1.1.110 上 `USRKEY`/`WVLOCK` 已无实际作用，与"970 起解锁校验改走 oeminfo 的 HWSB/RSA"一致。

另一方面，810 的 board fastboot（EMUI 10.1.0，`Chipset-orlando10.1.0.(0HFD)_FASTBOOT`）里本来就没有解锁处理器（见上文 710/810 对比），所以即使 nvme 字段还在，也没有命令路径会用到它。需要注意，这份 board fastboot 的版本高于工程机的 stock fastboot（`Chipset-orlando9.1.1.(05BN)_FASTBOOT`，密文，未分析）；两者不是同一版本，9.1.1.110 与 9.1.1.185 的 bootloader 是否相同也未验证。

### oeminfo 中的状态项

`oeminfo` 以 item 表的形式组织，每项有名称和值。与锁定相关的项目有 `verified-state`（索引 0x203）、`fblock`（0x206）、`userlock`（0x207）和 `check-su`（0x208），当前值全部为 0。board fastboot（EMUI 10.1.0 版本）中的 `hwdog_certify` 代码读取的是 0x208。这些是旧方案的 item，0x206 和 0x207 的值与当前实际锁定状态并不对应，说明当前 bootloader 的判定不依赖它们。

### bl2 的日志

stock 固件的 `bl2`（4 MiB）代码区是加密的，但保留了大量明文日志字符串，其中包含锁定检查的关键信息：

```
get_oeminfo: oeminfo read id = 1520
ERROR: oeminfo index 1520 not find
hwdog_certify.lock_state.fb_lock_stat = 1
hwdog_certify.lock_state.user_lock_stat = 0
hwdog_certify.lock_state.check_root_stat = 0
hwdog_certify.lock_state.check_sign_stat = 0
[fastboot]: get_poweronlockflag, line:1087 :begin get oeminfo data
get_oeminfo: oeminfo read id = 88
```

由此可知，当前 bootloader 的 `hwdog_certify` 逻辑读取 `oeminfo` 的 1520 号 item，`get_poweronlockflag` 读取 88 号 item。但在 dump 出的普通 `oeminfo` 中找不到这两个 item，对应的索引值在整个文件中都没有出现。这说明锁定判定所需的数据不存放在普通世界可读的 `oeminfo` 中，更可能位于安全世界（TEE、trustfirmware 或安全存储）。`bl2` 中没有 `oem unlock` 字符串，印证了该命令已被移除。

### stock fastboot 与 board fastboot

stock 固件的 `fastboot` 分区（12 MiB）是加密的 secure image，无法分析。而通过 COM1.0 加载的 board fastboot（3,044,352 字节，EMUI 10.1.0，版本串 `Chipset-orlando10.1.0.(0HFD)_FASTBOOT`）是未加密的 AArch64 程序，可以用来参考同一代硬件上 fastboot 的实现。它包含 `oem unlock`、`oem hwdog certify enc begin`、`slock`、`oem hwdog certify set`、`oem relock`、`flashing lock`、`poweronlock` 等命令字符串，以及 `huawei_fblock: PHONE_RELOCKED` 这样的回锁日志；这些字符串并不表示命令可用——`oem unlock` 与 `oem hwdog certify` 的处理器在该版本中已不存在（见上文 710/810 对比）。

需要注意，board fastboot 与 stock 2.0.291 的 bootloader 不是同一版本，它读取的锁定 item 和校验方式都属于旧方案，只能作为参考。

## RSA 校验的分析

board fastboot 中的签名校验由华为的 SecAPI 完成，相关函数名包括 `sec_crypto_rsa_prim_encrypt`、`rsa_pkcs1_type1_padding_check`、`common_crypto_hash`、`common_pkcs5_pbkdf`、`data_set_SHA256_RSA_check_kp`、`signature_verify`、`data_RSA_public_decrypt` 以及与 PBK 相关的 `data_PBK_enc`、`set_buf_for_PBK`、`add_hun_for_PBK`。

从这些函数名可以判断，解锁码和 `slock` 的校验采用的是带 PKCS#1 type 1 填充检查的 RSA 签名，摘要算法为 SHA-256；指数很可能是 65537（`oeminfo` 中 `0x010001` 出现了 13 次）。PBK 和 PBKDF 相关函数对应旧的 16 位解锁码校验路径。SecAPI 的命名方式和错误信息（`SecAPI: %s: RSA PKCS1 encrypt failed`）表明它可能只是普通世界的接口层，实际的密码运算在安全世界中执行。

针对这套机制可以得出以下判断：

- RSA 算法本身没有可利用的弱点：指数不是 3，有填充检查，有摘要，不是裸 RSA。可能存在的问题只会在实现细节中，例如填充检查是否完整、摘要比较是否严格、`slock` 长度处理是否正确、签名是否同时覆盖 token、设备序列号和锁状态。
- `oem hwdog certify enc begin` 返回的 token 是设备生成的挑战值，是公开信息。设备随机数质量的影响仅限于 token，而 token 本身不是密钥。
- 用于验证的 HWSB 公钥在设备上，用于签名的私钥在华为的签名服务中。用 `huawei` 之类的字典去"猜测" RSA 私钥在密码学上不成立：RSA 私钥是两个大素数的乘积关系，与口令无关。只有当密钥对本身由可预测的种子在设备上生成时，这类攻击才有意义，而现有证据表明 HWSB 是华为的生产级公钥。
- 旧解锁码路径属于口令类校验，但官方解锁码服务于 2018 年 5 月关闭，而且 EMUI 9.1.1 之后的固件把 USER Lock 固定为锁定，这条路径在当前系统上无法使用。

## 结论

永久解锁目前没有可行途径，原因可以归纳为四点：

1. `oem unlock` 已从 bootloader 中移除，USER Lock 在系统侧固定为锁定。
2. FB Lock 的解除依赖华为私钥签名的 `slock`，设备上只有公钥。
3. 新版 bootloader 的锁定判定数据不在普通世界可读的分区中，Android 侧的 root 无法读取或修改。
4. 降级到旧固件的路径被 `vrl` 阻断；2026-12-31 实测即使通过临时 FB 解锁 + Full OTA 直刷绕开 recovery 侧检查，EMUI 9.1 也无法启动（黑屏、无 eRecovery/fastboot），设备随后已通过 COM1.0 + 完整 2.0.291 恢复。**降级法基本被否决**（失败根因未定位；这不是 VREGBYPASS 假设的证实）。

其中第 1、2、3 点是硬性限制，没有绕过办法；第 4 点对应的组合路径已被实测否决。永久解锁与降级两条方向均无继续推进的实际途径。

### 810 卡在历史分界线上

从 2027-01-01 的 loader 对比（详见[附录](appendix/2027-01-01-kirin-loader-unlock-analysis.md)）看，810 是麒麟解锁生态里最不利的一代——同时错过了两边的福利，又提前吃到了新加的门槛：

- **没有 970 及以前的口令式解锁福利**：官方解锁码服务于 2018 年 5 月关闭，EMUI 9.1.1 起 USER Lock 固定为锁定；nvme 的 `USRKEY`/`WVLOCK` 在本机已实测无实际作用（写入后 `oem unlock` 仍 `invalid command`，启动链也不校验它）。而 970 的 fastboot 还保留着完整的 `usr_fastboot_unlock` 原厂处理器。
- **没有 710 那样的"原厂处理器 + 社区补丁"组合**：710 能解锁是因为原厂 fastboot 保留了 `usr_fastboot_unlock`，Kirin-Tool 的 loader 再把 `isec_userlock_check` 打桩为恒通过。810 的构建里解锁处理器和全部相关字符串已被移除，连"打桩"的对象都不存在——要解锁就得找到一份含处理器的工厂/工程 fastboot，公开渠道没有。
- **提前吃到了 990 代的加密门槛**：xloader signed+encrypted（710 仍是明文）、密钥移入 crypto engine（fuse 不再可读）、bootloader 分区正文密文。想拿明文 loader 只能把设备当 oracle（盲打 xmodem 漏洞），想改引导链又没有 990 那样的公开研究覆盖面。
- **连 COM1.0 通道也变得更加繁琐**：970 及以前 head-resend 之外还能直传；810 要先 null + 物理拔插才能重新枚举，且通道通了也没用——fastboot 里没有解锁命令。

总结：970 及以前还保留着原厂解锁处理器，990 之后形成了较充分的公开研究；而 810 两方面都缺乏——口令式解锁已失效，针对它的公开分析也少。这也是本项目实际路线暂时避开永久解锁的原因：工程机走 FBLOCK=0 直接刷 kernel，零售机走 COM1.0 + patched loader 的临时解锁，两者都不是永久解锁。

尚可继续的研究方向有两个。一是反汇编 board fastboot 中 `hwdog_certify`、`huawei_certify` 和 SecAPI 的调用，检查填充、摘要和签名覆盖范围是否存在实现缺陷；二是研究安全世界本身，这需要 TEE 或 trustfirmware 的漏洞，难度远高于内核提权。两者都不在当前研究范围内。
