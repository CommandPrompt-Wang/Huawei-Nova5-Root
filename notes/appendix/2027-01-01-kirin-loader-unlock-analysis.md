# Kirin 710/810/970 fastboot loader 解锁路径对比（2027-01-01）

> 整理后的结论见 [../04-bootloader-unlock.md](../04-bootloader-unlock.md)。文中产物路径相对当时的工作区（未随仓库）。

## 0. 起因与工具

Kirin-Tool 的 "Unlock Bootloader" 入口只对 `hisi710` / `hisi970` / `hisi980` / `hisi990` 显示（`UpdateSecurityUI` 的 `isSupported` 仅列这四个），810 不在此列。其解锁流程（`MainWindow.xaml.cs`、`FirmwareUnlocker.cs`、`FastbootClient.cs`）分两步：

1. "Unlock Fastboot"：通过 COM1.0 把工具自带的 loader 套件（`loaders\<cpu>`：null/xloader/uce/fastboot）加载到 RAM；
2. "Unlock Bootloader"：向这份 RAM 中的 fastboot 发送 `fastboot oem unlock UUUUUUUUUUUUUUUU`（16 个 `U` 的占位码），随后提示按电源键，以输出出现 `The device will reboot and do factory reset` 为成功判据。

为确认 710 与 810 的差别，将 Kirin-Tool 的两份 loader 解开对比。`.ktl` 为 Kirin-Tool 自有容器（`Security/CryptoUtil.cs`：uint16 大端长度 + RSA-OAEP-SHA256 加密的 AES key + 16 字节 IV + AES-CBC/PKCS7 密文；RSA 私钥来自源码 `Constants.FBK` 中 4 层 base64 的 PEM），解开的载荷是**明文 AArch64 二进制**（原厂 secure image 的 0x80 头 + 密文正文格式已被社区解过；Kirin-Tool README 仅致谢 "kasnria001 for decrypted xloaders"，解密方法未公开）。810 的解出结果与 `1_Bootloader\loaders\fastboot.bin` 一致（3,044,352 B 加 16 字节 PKCS7 padding）；710 为 4,671,504 B，970 为 5,986,320 B。

三份 fastboot 的版本串（`fastboot_version=` 后面的内容）：

| loader | 版本串 | 对应系统 |
|---|---|---|
| 710 | `Chipset-miami9.0.1.35(00JE)_FASTBOOT` | EMUI 9.0.1 |
| 810 | `Chipset-orlando10.1.0.(0HFD)_FASTBOOT` | **EMUI 10.1.0** |
| 970 | `Chipset-boston8.0.1.001(028E)_FASTBOOT` | EMUI 8.0.1 |

工程机 9.1.1.110 的启动参数里是 `fastboot_version=Chipset-orlando9.1.1.(05BN)_FASTBOOT`——与 810 loader 的版本（10.1.0）不同，其 fastboot 分区是密文，未分析。因此下文对 810 的分析针对的是 **EMUI 10.1.0 的 board fastboot**，不能直接套到 9.1.1.110 的 stock fastboot 上。

反汇编使用 Capstone。710 与 970 的内嵌符号表（nm 风格）可按名字查函数；810 无符号表。IDA 批处理（`idat -A -S`）在本机未能执行（脚本未运行，普通 PE 亦非零退出），故采用脚本化反汇编；供 IDA 使用的 ELF 外壳见产物清单。数据指针以链接基址 `0x3C000000` 存储，减去 `0x20000000` 即装载地址：710/810 装载基址为 `0x1C000000`，970 为 `0x16800000`。

## 1. 970：有锁功能的原厂实现，没有 Kirin-Tool 痕迹

- 970 fastboot 里有完整符号表（24,828 个），`usr_fastboot_unlock` @0x16823884（0x324 B）、`isec_userlock_check` @0x16824ae8（0x224 B）、`fastboot_cmd_lock_state_chk` @0x16815f84（0x13C B）。
- `isec_userlock_check` 开头是正常函数序言 `fd 7b bc a9 fd 03 00 91 ...`，未被打桩。
- 全文 0 处 `Kirin-Tool` 字符串。

## 2. 710：原厂解锁流程 + 解锁码校验被补丁为恒通过

710 有 7,802 个符号。命令表流程：

- 顶层命令表（文件偏移 0x3a16a0-0x3a17a8 一带，24 字节一项：名字指针/长度/保留/处理器）里有 `oem ` → `0x1c016428`（oem 子命令分发器），另外还有 `getvar:`、`download:`、`erase:`、`flash:`、`reboot`、`upload_memory:`、`upload_emmc:`、`upload_storage:`、`ultraflash:`、`dump:`、`signature:` 等（810 的顶层表没有 `dump:`/`signature:`/`upload_*:`，多一个 `ultraflash:`；810 的顶层表更短）。
- oem 分发器（0x1c016428）查两张表：64 项静态 oem 子命令（`boot`、`erase_storage_all`、`read`、`write`、`ddr_para`、……）和 28 项附加表（`sec_unlock`、`sec_relock`、`get-lockstate`、`oeminfoerase`、`oeminforead`、`get-sn`、……）。88 项里**没有名为 `unlock` 的子命令**——`oem unlock` 根本不走这个分发器。
- 走的是另一张**命令名 → 处理器**配对表（0x3a24e8 起，16 字节一项），其中：
  - `oem unlock` → `usr_fastboot_unlock` (0x1c027aa0)
  - `flashing unlock` → 同一个
  - `oem relock` / `flashing lock` → `usr_fastboot_relock` (0x1c027e14)
  - `oem lock-state info` → `cmd_hwdog_certify_info`
  - `oem get-bootinfo` → `cmd_lock_stat_info`
  - `oem check-image` → `cmd_image_sign_check`
- `usr_fastboot_unlock` 的流程（华为原厂实现，保留原厂字符串 `FAILalready fastboot unlocked`、`FAILcheck password failed!`、`You choose not to unlock the phone`、`If you unlock the bootloader`、`Your device has been unlocked and ...` 等）：
  1. 读状态 `[ctx+0x30c]`，已解锁则回 `FAILalready fastboot unlocked`；
  2. `bl isec_userlock_check` 校验解锁码（校验失败会累加次数并提示 `FAILcheck password failed!`）；
  3. 成功 → 置 `[ctx+0x30c]=1` → `comm_write_misc_msg(6)`（重置标志）→ `oeminfo_lock_stat_write`（写 oeminfo）→ `reboot_factory`。
- **补丁**：符号表写 `isec_userlock_check` 大小 0x294 字节，而实际 0x1c029210 处是

  ```
  1c029210: 00008052   mov w0, #0
  1c029214: c0035fd6   ret
  ```

  紧接 0x1c029218 起为原函数体（正常序言，延续至 0x1c0294a4，合计 0x294）。原函数头两条指令被覆盖为"返回 0"；`usr_fastboot_unlock` 中 `cbz w0, 成功路径`，因此解锁码校验恒通过，任意 16 位码（含 Kirin-Tool 的 `UUUUUUUUUUUUUUUU`）均判定正确。原函数体内保留读取 oeminfo 0x112 项、调用 `password_PBK_SHA256_RSA_check` 的校验逻辑。
- 710 的屏幕 banner 被改为 `FASTBOOT MODE... Kirin-Tool ... Download from:`。

## 3. 810（EMUI 10.1.0 board fastboot）：该构建不含解锁处理器

- 810 无符号表；靠字符串引用和结构对比定位。
- `oem unlock` / `flashing unlock` 字符串在 810 里只出现在两个**权限白名单数组**（入口 0x2d3510、0x2d3718 附近）中，**没有任何 name→handler 配对项**。
- 810 的 oem 分发器（0x1c00e04c）查 15 项静态表（`boot`、`erase_storage_all`、`hisee_mntn`、`get_socid`、`uart`、`battery_present_check`、`get_flash_count`、`get_nv_count`、`get_sub_socid`、`hhee`、`poweronlock_unlock`、`get_poweronlock_value`、`get_poweronlock_info`、`lcd dpd` 等）和 26 项附加表（`get-product-model`、`oeminfoerase`、`oeminforead`、`get-sn`、`reboot`、`recovery`、`bfr:` 等）。同样没有 `unlock`。
- 子命令未匹配时，oem 分发器于 0x1c00e174 直接返回 `FAILinvalid command`（710 对应路径相同：0x1c016574 → 0x1c01658c）；顶层分发器未匹配时同样返回该消息。
- 810 里这些解锁流程字符串的计数全部为 0：`already fastboot unlocked`、`check password failed`、`You choose not to unlock`、`Do not unlock bootloader`、`If you unlock the bootloader`、`userlock_hamc`、`oeminfo_lock_stat_write`、`isec_userlock_check`（710 都有）。
- 810 保留锁状态权限检查函数（0x1c01a398，对应 710 的 `fastboot_cmd_lock_state_chk` 0x1c016f30）：比对 `oem unlock`/`flashing unlock` 与两张白名单（50/51 项、64 项），按状态位（810 ctx 偏移 0x104/0x108/0x114，710 为 0x308/0x30c/0x318）决定放行或拒绝；unlock 命令会尾调用 FRP 检查函数。但白名单中即使存在该名字，**分发器内没有对应的 handler 可调用**，最终仍返回 invalid command。

## 4. 设备实测（工程机 9.1.1.110）

- 工程机 9.1.1.110 的 stock fastboot 中，`oem lock-state info` 可应答（FB UNLOCKED / USER LOCKED），`getvar all`、`oem unlock <16位码>`、`oem hwdog ...` 全是 `invalid command`；`adb reboot fastboot` 在 9.1 上进不了 fastboot（无 fastbootd，回系统），要用 `adb reboot bootloader`。
- nvme 只读分析（HisiNve-Py，离线解析 701 项、7 个活动块、4907 项 CRC 全过；工具把 SoC 误判成 Kirin 990，忽略其 SoC 检测）：
  - **工程机 9.1.1.110 的 nvme `FBLOCK=0`（Unlocked）**，零售机 2.0.291 为 `1`（Locked），两台 `WVLOCK`/`USRKEY` 均为 0x55 占位。此前按原始十六进制手读时把 item 头的 `valid_size=1` 当成了值字节，误记为"两者相同"；此更正。
- 写回实验：在工程机当前 nvme 备份上将 `USRKEY` 写为 `SHA256("1145141919810398")`（仅改 7 个活动块各 36 字节，重算 CRC，verify 通过；WVLOCK、FBLOCK 未动），dd 写回 `/dev/block/by-name/nvme` 并回读校验。`adb reboot bootloader` 后执行 `oem unlock 1145141919810398` **仍返回 `invalid command`**，lock-state 不变；随后系统正常启动（说明启动链不校验 USRKEY）。已 dd 还原原始 nvme。
- 备份：`1_Bootloader\backups\20270101_eng_9.1.1.110\nvme_pre_mod.bin`（SHA256 `e900fcac…db3a08`）；测试镜像 `tools\work\nvme_now_usrkey.img`。

## 5. 产物

| 路径 | 内容 |
|---|---|
| `tools\hisi-nve-py\` | HisiNve-Py（离线 nvme 解析） |
| `tools\work\kt_dec\hisi710_fastboot.bin`、`hisi970_fastboot.bin` 等 | 由 `.ktl` 解出的明文 loader（分析用） |
| `tools\work\ida\710.elf`、`810.elf` | 装载基址 0x1C000000 的 ELF 外壳，可用 IDA GUI 打开 |
| `tools\work\oem_dyn_710_810.txt` | 710/810 oem 子命令表清单 |

## 6. 结论

- 710 可解锁的原因是**华为原厂 fastboot 保留的 `usr_fastboot_unlock` 处理器**（含 oeminfo 写锁状态与工厂重置流程），叠加 Kirin-Tool loader 将 `isec_userlock_check` 补丁为恒通过，故任意 16 位码均可（Kirin-Tool 使用 16 个 `U`）。
- 810 的 EMUI 10.1.0 board fastboot **不含解锁处理器**（解锁相关字符串已全部移除），`oem unlock` 因此返回 `invalid command`——并非锁状态拒绝，也不存在"改写状态位"的绕过路径。这与"EMUI 10 起移除 `oem unlock` 与 `oeminfo_lock_stat_write`"的公开说法一致。
- 解锁 810 需要一份仍含 `usr_fastboot_unlock` 且能通过芯片验签加载的 fastboot（工厂/工程版本），公开渠道暂无；`.ktl` 只是第三方容器，底层明文依赖社区（kasnria001）对原厂 secure image 的解密，方法未公开。关于"810 卡在历史分界线上"的讨论移至正文 [04-bootloader-unlock.md](../04-bootloader-unlock.md) 的结论一节。
