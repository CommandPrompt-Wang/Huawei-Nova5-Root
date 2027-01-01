# 工程机 9.1.1.110 只读侦察记录（2027-01-01）

> 本轮只做只读/离线工作，未重启设备，未写入任何分区。计划见 [../10-future-work-2027.md](../10-future-work-2027.md)。

## 1. libBootloaderOeminfo 与 oeminfo 0x5f

- `/vendor/lib64/libBootloaderOeminfo.so` 导出 `check_Bootloader_Lock()`（读 oeminfo item 0x5f 的 4 字节，返回 bit0）和 `operate_Bootloader_Lock(bool)`（读 0x5f，置/清 bit0 后写回）；`rmt_oeminfo_read/write` 来自 `liboeminfo.so`。
- 唯一调用方是防盗窃 HAL `/vendor/lib64/hw/vendor.huawei.hardware.huaweiantitheft@1.0-impl.so`，接口为 `vendor.huawei.hardware.huaweiantitheft@1.0::IHuaweiAntiTheft` 的 `checkBootloaderLock` / `operateBootloaderLock`。
- 设备上确认：
  - HIDL 服务已注册：`lshal` 显示 `vendor.huawei.hardware.huaweiantitheft@1.0::IHuaweiAntiTheft/huaweiantitheft`；
  - `/dev/socket/oeminfo_nvm` 存在；`oeminfo_nvm_server` 运行于 `u:r:oeminfo_nvm:s0`；
  - root（`u:r:su:s0`）下用 NDK 编译的小程序 dlopen `libBootloaderOeminfo.so` 调用 `check_Bootloader_Lock()`，返回 0；同进程直接调 `rmt_oeminfo_read(0x5f, 4, buf)` 返回 −1；
  - logcat 对应记录：`OeminfoReadValidData:index(24), oeminfo data not find !!!!`、`OeminfoReadData, index(95) fail to read oeminfo`、`OinvCmdHandler: pid 8265, operation oeminfo_read and ret -1 fail.`——即 **oeminfo item 0x5f（95）在设备上不存在**（不是权限被拒）；`check_Bootloader_Lock()` 的 0 是读取失败后的默认值。
- 结论：设备没有设置防盗窃 bootloader 锁（0x5f 缺失），该接口不是当前可用的解锁杠杆；也没有从中读出任何锁状态。
- 非破坏性补充：`liboeminfo` 的权限检查在 `oeminfo_nvm_server` 端按进程做（日志中有 `process %s do not has permission ...` 模板），本次 root 进程的读取未被判权限拒绝，而是数据不存在。

## 2. TEE 客户端与 TA（部分）

- 9.1 ROM 的 HIDL 服务：`vendor.huawei.hardware.libteec@2.0::ILibteecGlobal/default`（`openSession` / `invokeCommand` / `closeSession`；实现中有 `CheckInputPidUidEij`、`insert_AuthInfo` 等权限逻辑）。
- `/vendor/bin/*.sec`：19 个 UUID TA 包 + 11 个 `fpkit_*_ta.sec`（指纹）。UUID 对应 ROM 客户端库的映射已抽样（`libhwkeymaster_ca.so`、`libtrustzone_key_manager.so`、`libAntiTheftCA.so`、`libstorekeybox.so`、`libFaceIDCA.so`、`libPanPay.so`、`libVoiceIdCA.so` 等），未见 secboot / fastboot 解密相关的客户端。
- `libhisec.so`（68 KB）字符串无 userlock/derive 痕迹；`libteec*`、`libtrustzone_key_manager.so` 中亦未找到 `derive_seckey` / `userlock` / `oeminfo_lock` 字符串。710 的 `userlock_hmac` 用 secboot 的 `derive_seckey`（tag `USER`）在安全世界派生密钥，Android 侧暂无对应接口。
- 未完成：TA 的完整清单、`ILibteecGlobal` 权限配置、`/eng` 目录与 `service list` 全量枚举、oeminfo 全量 item 解析。

## 3. 810 xloader 分析（10c：社区 10.x 明文；起点）

> **命名约定：下文说"xloader"时指哪一份**
>
> | 记号 | 说明 | 出处 | 状态 |
> |---|---|---|---|
> | **10c** | 社区（Kirin-Tool）的 10.x xloader，build `Oct 25 2021`；配套 fastboot `Chipset-orlando10.1.0.(0HFD)` | `tools\work\kt_dec\hisi810_xloader.bin`（163,840 B，`.ktl` 解出） | 明文 ELF |
> | **910** | 本机 9.1.1.110 sda 0x0 起的 `xloader` | `tools\work\eng91_recon\raw_sda.bin` 0x0–0x29000 | 密文（头块可见） |
> | **910i** | 本机 9.1.1.110 sda 0x40000 起的 `xloader_inse`（ELF 在 0x41000） | 同上；`tools\work\xloader_inse_2019.bin` | 明文 ELF，build `Mar 26 2019`，inSE 变体 |
> | **9185** | 9.1.1.185 包内 `XLOADER` 条目的 `xloader` 部分 | `dload_911\update_sd_base.zip` → `UPDATE.APP` → XLOADER（208,896 B） | 密文 |
> | **h2** | HarmonyOS 2.0.291（2.0.291 包）内 `xloader` | `999_OTA\2.0.291_entries\xloader.img`（204,800 B） | 密文 |
>
> **§3.1–§3.15 只分析 10c**；凡没写记号的"xloader"都指 10c。910/9185/h2 是密文，只能看头块/长度；910i 是明文但属于 inSE 变体。

- 用 Kirin-Tool 的私钥（`kt_fbk_decoded.pem`）解开 `loaders\hisi810\xloader.ktl`、`uce.ktl`，得到明文 `hisi810_xloader.bin`（163,840 B）、`hisi810_uce.bin`（53,248 B）——即 **10c** 和 `uce-10c`。
- xloader 装载地址 0x22000，入口 0x23154（pwn 目标 0x23155）；代码为 **Thumb-2（AArch32）**，不是 AArch64。
- 字符串（文件偏移→VA 加 0x22000）：`XLOADER!`（0x115c）、`hisee_img`（0x21f78）、`hisee_fs`（0x21fb8）、`fastboot`（0x21ff8）、`Flash boot mode to read fastboot!`（0x1ce7a）、`xloader main download mode to get fastboot!`（0x1ceab）、`ImgDlVerify fail!`（0x1cefd）、`UceDlVerify fail!`（0x1ce4c）、`sec verify err/succ`（0x1f2fe/0x1f31b）、`memcpy pubkey hash fail.`（0x1f0ce）、若干 `efuse` 读/写错误串。
- 反汇编定位到 "sec verify" 封装函数（VA 0x330ec）：按 `[r4+0xc]` 分支，调用 0x393ac、0x39440（其内部 `mov r1,#0x1000; b 0x39f4c`）、0x394a0 等校验子函数，使用 `sec verify err/succ` 日志；`dbg verify err.` 在 VA 0x331a8 附近函数。这些函数呈现为 VRL 头 / 证书（0x1000 字节块）校验路径。
- 对整份 xloader 扫描：无 `AES` 字符串、无 AES S-box、无 SHA-256 K 常量（大小端都查过）、无 `SMC`/`HVC` 指令（线性反汇编中出现的少量 `svc` 位于数据区）。**xloader 自身看起来只做签名校验，不做 fastboot 映像的对称解密**——与"fastboot 为密文、解密在后续安全阶段（TEE）"的判断一致。
- 未完成：确认 `sec verify` 后端是否调用安全世界（SMC/专有寄存器）；确认 xloader 是否加载 hisee/trustfirmware 并触发解密；fastboot 分区读取与跳转路径。

### 3.1 ELF 结构（补充）

- 文件 0x1000 起是标准 ELF32（`e_machine=0x28` ARM，`e_entry=0x23154`，9 个 program header）：
  - PH1（RX）：file 0x154 → VA 0x23154，size 0x215d4（代码段，`0x23154-0x44728`）；
  - PH2（RW）：file 0x21728 → VA 0x44728，size 0x58d8（数据段，含字符串与分区表）；
  - PH3–PH8：VA 0x6000d000 / 0x60000000 / 0x60001000 / 0x60012000 / 0xbfc21000 等，均在 Kirin-Tool 这份 163,840 字节载荷之外（ELF `e_shoff=0x33094` 也超出文件长度）；这份 xloader 在 PH2 末尾被截断。
- 入口代码是一串初始化调用（`bl 0x243a8`、`bl 0x232cc`、`bl 0x2…` 等），符合 bootloader 的 init 序列。
- 数据段里的分区表结构（0x40 字节/项，name 内嵌）包含：`xloader`、`reserved1`、`vrl_backup`、`nvme`、`ddr_para`、`lowpower_para`、`batt_tp_para`、`hisee_img`、`hisee_fs`、`fastboot`、`vector`、`reserved4`、`hibench_img`；附近有 `find_ptn`、`no partition table for storage type`、`Invalid boot partition type` 等字符串，`0x3e6b0` 是分区查找函数（0x40 字节步长遍历）。
- `hisi810_pack`（下载的工厂包）里的 `xloader.img`（163,840）、`uce.img`（53,248）、`fastboot.img`（5,197,824）是 **0x80 字节明文头 + 密文正文的 secure image**（头内 "fastboot"/"reserved for dieid"/"breserved"；0x1000 起熵 7.96），与 Kirin-Tool 解出的明文 loader 不同（SHA1 不同）。9.1.1.110 的 `fastboot` 分区 dump（`eng91_fastboot.bin`，12 MiB）从 0 起就是高熵（4K 熵 ~7.96，前约 4.7 MiB 有数据，后 7.6 MiB 为 0），**连 0x80 头的明文串都没有**——和 pack 的 secure image 形式不同，需要后续对照原始 fastboot 分区/包内 FASTBOOT 条目确认格式来源。

### 3.2 调用关系与 `sec verify`

- `0x330ec`（sec verify 封装）的 4 个调用点：
  - `0x234ce`：构造 verify 描述（`[sp+0x20]` 起的结构，含 dest `0x1c000000`、类型 `0xb`、字节 `sb`、两个 pc 相对指针），在 `0x232fc` 函数内；同一函数前部有 `0x24bac`（读镜像/写内存相关）与 `bl 0x240e8` 等；分支里出现 `0x60000000`（`0x236e8`，`mov r1,#0x60000000; mov r2,#0xd000`，长度与 uce 大小 0xd000 一致）。
  - `0x235d6`：通用分区图像校验路径（`r0<<5` 索引的分区表项、`r6+0x2c/0xc`）。
  - `0x2363c`：另一个镜像（带 `0x60000000` 校验/比较）。
  - `0x23866`：一次校验前有 0x1000 字节的拷贝/比对（`0x239da`/`0x23a12`）。
- `0x330ec` 内部调用 `0x393ac`、`0x39440`（→ `0x39f4c`，`mov r1,#0x1000`）、`0x394a0`；这些子函数与 `memcpy pubkey hash fail`、`fill cert err`、`1st/2ed/3rd cert ptnname err` 等字符串组相关，形态是 **VRL 头/三张证书的解析与签名校验**。
- 全镜像（163,840 B）扫描：无 `AES` 字符串、无 AES S-box、无 SHA-256 K 常量、无 ARMv8 加密扩展指令（aese/aesd/sha*）、无 `smc`/`hvc` 指令；线性反汇编中出现的 `svc` 位于数据区，不是代码路径。

### 3.3 小结

- xloader 是明文 Thumb-2 ELF，负责 **VRL/证书签名校验**（efuse 公钥哈希）与分区读取（含 `fastboot` 到 `0x1C000000`、`hisee_img`/`hisee_fs`、`uce` 到 `0x60000000`）。
- 在 xloader 自身代码里**没有看到 fastboot 密文的对称解密实现**，也没有安全世界调用指令；这解释了"fastboot 在盘上是密文而 xloader 只有签名校验"的现象。
- 下一步待办：确认 `0x60000000`/UCE 角色（是否硬件加密引擎/固件）、确认解密由哪一阶段完成（可能需要在真实 fastboot 镜像头部/格式或"hisee"加载路径上继续追）；`hisi810_pack` 的加密 `fastboot.img`（0x80 头）与 9.1 分区 dump 的形式差异也需对照。

### 3.4 secure image 容器与解析代码（补充，2027-01-01）

- 这份 Kirin-Tool xloader 明文（163,840 B）的前 0x1000 字节仍是原 secure image 容器的头块：三处 magic `0xE291F358` 位于 **0x80、0x34C、0x618**（对应三条 header 记录起点 0x0 / 0x2CC / 0x5A0，步长 0x2CC——与 2.0.291 静态分析的数字一致）；0x1000 起是明文 ELF。
- 对照：同一来路的 `hisi810_pack` 的 xloader.img（同大小）在 0x1000 起为密文（4K 熵 7.95，无 ELF），说明 Kirin-Tool 的 `.ktl` 里装的是**解开 secure image 正文后的明文**版本（保留头块）。
- xloader 代码里确实有 secure image 头解析：`0x3a0a0` 检查 `[buf+0x80] == 0xE291F358`、`[+4] == 0x10000`，读取 `0x73` 等参数；`0x39fbc`（取 `buf+0x80`）、`0x3a0d4`、`0x3a158` 等接着解析参数区/段表。所以 xloader 是**认识该容器格式的**（`sec verify` 链的一部分）。
- 同一段代码里出现 `0x60000000` / `0x6000f000` 之类的地址（`storage_read` 函数 0x24cxx 内），以及 `mov r1,#0x60000000; mov r2,#0xd000`（与 uce 大小 0xd000 一致）；该区域与 ELF 的 0x6000xxxx 段处于同一地址档，角色（uce / hisee / 其他）仍待确认。
- 三份 Kirin-Tool 的 fastboot 明文（710/970/810）在 0 处就是 AArch64 代码（`0d 00 00 14` ...），无 0x80 头；文件中后部各嵌有一个 ELF（710 @ 0x204938、970 @ 0x1B8BC8、810 @ 0x1C2968）和 `BOOTMAGICNUMBER!` 字符串。即它们与 xloader 不同：是**去掉容器头的裸载荷**。
- 9.1.1.185 包内 `FASTBOOT`（3,209,600 B）与 2.0.291 包内 `FASTBOOT`（3,252,544 B）都是 0x80 头 + 密文的 secure image（9.1 有 `reserved for dieid` 串，2.0.291 没有）；而工程机 9.1.1.110 的 `fastboot` 分区 dump（12 MiB）从 0 起高熵、无 `fastboot`/`reserved for dieid` 串、与包内样本不匹配——分区内容与 update 包样本关系待确认（可能分区里不是单一 secure image 记录）。
- 结论不变：xloader 自身代码**没有对称解密实现**（无 AES/SHA 常量、无加密指令、无 SMC/HVC）；它只做容器头解析 / VRL 证书校验 / 存储读取。设备上 fastboot 密文由哪一阶段解密仍需继续追（候选：0x6000xxxx 区域的 UCE、BootROM、或后续 hisee/trustfirmware）。

### 3.5 分区内容与包内样本的关系（2027-01-01 补充）

- 零售 2.0.291 的 `fastboot` 分区备份（12 MiB）与 2.0.291 包内 `FASTBOOT`（3,252,544 B）对照：**分区内容 = 包内镜像去掉前 0x1000 字节后的正文**（精确匹配前 3,191,140 字节，首个差异位没有）；其后还有 0x1DAEC0 字节的额外数据（头部 `a1 09 79 df…`，疑为第二份镜像——update-binary 中有 `FASTBOOT2`/`fastboot2_pre_write_func` 等字样）。也就是说，**包里的 secure image 头块（3 条 0x80 记录，含 magic `0xE291F358`、参数、IV）不在分区里**，分区从正文开始。
- 工程机 9.1.1.110 的 `fastboot` 分区（12 MiB，前约 0x4B8000 非零）与 9.1.1.185 包内 `FASTBOOT`（3,209,600 B）的正文不匹配（第一位就不同）——版本不同（9.1.1.110 vs 9.1.1.185）在预期内。
- 这带来一个新问题：如果分区里没有头块，xloader 从分区读 fastboot 时拿不到 magic/参数/IV——要么这些字段是随分区另有存放，要么头块只在刷机流程中使用、分区正文本身自解释（例如 IV 由 die ID/偏移派生）。待继续确认。
- 从 9.1 与 2.0.291 的 `update_sd_base.zip` 中提取了 `update-binary`（ELF，9.1 3,454,288 B / 2.0.291 3,612,168 B）。其字符串包含：`huawei_update_fastboot() open emmc_fd`、`FASTBOOT`/`FASTBOOT_A`/`FASTBOOT_B`/`FASTBOOT2`、`fastboot1_pre_write_func`/`fastboot2_pre_write_func`、`reset fastboot lock state to locked success/failed`、`erase userlock flag successful`、`hw_fblock_init_func`、`RSA public decrypt failed!`、`getRsaDecryptData`、`AES-CBC/GCM Encryption/Decryption KAT`、`ApplyPatchForEncryptData`、`The teeos is encrypted, not allowed to upgrade`、`This phone is secureboot phone` 等；`dieid` 字样未出现。update-binary 自身有大量加解密/锁状态相关逻辑，后续可分析它如何写入 fastboot（是否改写/加密镜像）。

### 3.6 字符串引用方式与 fastboot 读取流程（2027-01-01 补充）

- xloader 的字符串引用不是绝对指针，而是 **PC 相对偏移字面量**：`ldr rX,[pc,#imm]` 取到一个偏移，随后 `add rX,pc` 得到 VA（所以前面按"绝对指针"扫描找不到这些引用）。按此方式解析出：
  - `0x2333c` 附近读 `"vrl"`（回退路径）；`0x233cc` 读 `"fastboot"`；`0x234be`/`0x23806` 读 `"download"`；`0x235ca` 读 `"normalboot"`；`0x2362e` 读 `"x_s"`；`0x23810` 读 `"fastboot"`。
- 函数 `0x232fc`（正常启动路径）：先经 `0x24bac` 读 `"vrl"` 的 0x1000 字节（调用栈参数含 `0xbfc20000` 与 `0x1000`）；随后按 `0x8000` 字节分块读 `"fastboot"`（循环里计算 `0x3C000000+offset` 作为参数）；每块之后调用 `0x240e8(0xbfc20000)`（一个地址范围换算函数，检查 0x10000000 / 0x60000000 等区间），再调用 `0x238bc(…, r2=fp, …, r7=分块长度)`；循环结束后构造 `0x330ec`（sec verify）的验证描述符（含 type `0xb`、字符串 `"download"` 等字段）。
- **新发现：`0x238bc` 是硬件/安全邮箱命令函数**。它把参数写到寄存器块 `0xbdf30600` 的 `+0x208/+0x20c/+0x21c/+0x220…+0x230`，写入常量 `0xcff22000`（+0x230）并置 bit0 触发，轮询 `+0x230`/`[base]` 的 bit；`0x238bc` 的调用点是 `0x2337e`（读 vrl 之后）与 `0x23422`（每个 fastboot 分块之后）。
- 另有 `0x32f10` 调用（0x2339c）携带常量 `0x5a5a0101`、`0x5fe000` 等（疑似另一层安全/镜像协议魔数，待确认）。
- 小结（本轮）：xloader **确实会以"寄存器邮箱"的方式和某个硬件/安全实体交互**（地址 `0xbdf30600`，见 `0x238bc`）——这可能是"调用安全世界/TEE"的接口（也可能是一个硬件处理引擎），而且它正好用在读取 vrl 与 fastboot 分块之后。`fastboot` 的解密/校验是否经这个接口完成，需继续确认 `0x238bc` 对应的实体和命令语义（0xcff22000 是什么命令、参数 r0..r3 的含义）。

### 3.7 设备树与 0xbdf30600 / 0xbfc20000 的归属（2027-01-01 补充）

- 通过只读方式查看了工程机 `/proc/device-tree` 与 dts 分区 dump（`HDUT` 魔数，1 MiB）：
  - 顶层有 `hisee@0x0`（compatible `hisilicon,hisee-device`，`reg=0`）、`hhee@0`、`trusted_core`、`hkip_atkinfo@0`、`bl31` 等节点；
  - `reserved-memory` 中 **`fastboot-cma-mem` = 0x3c000000–0x40000000（64 MiB）**——正是 xloader 读分块时用的 `0x3C000000` 区域；另有 `fastboot-gcda` @0xc0000000（2 MiB）、`hibench-gcda` @0xc0200000（1 MiB）、`hisi_cma` @0x40000000（608 MiB）等；
  - **没有**任何 DT 节点/保留区覆盖 `0xbdf30600` 或 `0xbfc20000`——两者都落在 `0xba000000–0xc0000000` 这段 `reserved-memory` 未登记的空档里（可能属于 boot 阶段/安全世界专用内存，未暴露给 Linux DT）；
  - dts 分区 dump 里也有 3 处 secure image 魔数 `0xE291F358`（0x880 起）——dts 分区本身似乎也带 secure image 头，待确认（与当前问题关系不大）。
- 与 710 xloader 对比：710 有 `0x5a5a0101`、`0x3c000000`、`0x60000000` 常量，但**没有** `0xbdf30600` / `0xcff22000`；810 的邮箱接口（0xbdf30600 + 0xcff22000）是这一代新增/换用的。
- `0x240e8` 是对地址做区间判断的换算函数（检查 0x20000 / 0x10000000 / 0x60000000 / 0x6b000000 等区间，末段 +0x40000000 后再查 +0x400000，未命中则打日志返回 0）；对 0xbfc20000 的输入按当前反汇编看会落到"返回 0"分支——其确切语义（也许我读错的常量/分支条件）还需再核对。
- `0x238bc` 参数语义（据其寄存器写入顺序）：a0..a3 写入 base+0x220/+0x224/+0x228/+0x22c，长度相关写入 +0x208/+0x20c 与 +0x21c（`(scaled<<16)+len`），命令 `0xcff22000` 写 +0x230 并置 bit0 触发；调用点为读 vrl(0x1000) 后与每个 fastboot 分块(0x8000) 后，参数里分别带 `0x3c5fe000` 与 `0x3c000000+offset` 以及 `0x240e8(0xbfc20000)` 的结果。
- 下一步：确认 `0xbdf30600` 实体（可能需查其它芯片/固件文档或内核里的相关驱动/寄存器定义，如 `hisee`/`trusted_core` 的 IPC 机制）；解析 `0xcff22000` 命令含义；继续核对 `0x240e8` 与 `0x238bc` 的参数语义。

### 3.8 在其它镜像里检索邮箱地址/命令（2027-01-01 补充）

- 把 `91eng\eng91_kernel.bin`（gzip 载荷，解压 51,097,608 B）检索：**没有** `0xbdf30600` / `0xcff22000` 常量；`0xbfc20000` 仅出现 1 次，旁边 0x400 字节内没有可读字符串（疑似数据常量，未关联到符号）。内核里存在 hisee 相关字符串：`hisee_mntn_*`、`hisee_powerctrl_*`、`hisee_ioctl_*`、`hisee_register_core`、`rdr_hisee_*`、`hisee_encos`/`hisee_img`/`hisee_fs` 等（9.1 内核有 hisee 驱动/监控模块）。
- `91eng` 的 `teeos`（8 MiB，头 `5dc991df…`）、`trustfirmware`（2 MiB，头 `685ed434…`）、`secure_storage`、`vrl`、`misc` dump 里都没有 `0xbdf30600`/`0xcff22000`；teeos / trustfirmware 看起来是密文（除 trustfirmware 中 1 处 `hisee` 外几乎没有可读串）。
- 外网检索 `0xbdf30600` / `0xcff22000` 无相关结果。
- 结论：这两个常量只存在于 boot 阶段（xloader 及其后续），Android 内核/用户态与这些分区 dump 都不引用——邮箱实体很可能属于 boot 阶段的安全组件（如 hisee/trusted_core）而非 Linux 可见设备。
- 对 `0x238bc` 的一次试探性解读：调用 a0=0x240e8(0xbfc20000)、a1=0、a2=0x3c5fe000 或 0x3c000000+offset、a3=0、长度=0x1000/分块长度——a2 指向 `fastboot-cma`（0x3c000000 起）里的地址，a0 来自"地址换算"后的 0xbfc20000。假如 0xbfc20000 是 xloader 刚读入的密文缓冲区、0x3c000000 是输出（fastboot-cma），则 `0x238bc` 这条调用很像是"请安全引擎/安全世界处理该块并写入 CMA"。此解读尚未被证实。

### 3.9 `0x330ec` 的 verify 内部（2027-01-01 补充）

- `0x330ec` 调 `0x393ac`（解析证书/头部）后调 `0x39440` → 尾调 `0x39f4c`。`0x39f4c` 的行为：对传入缓冲区 `buf` 调 `0x3a0a0`（检查 `[buf+0x80] == 0xE291F358`、`[+4]==0x10000`），再读 `[buf+0x88]` 的段数/长度字段，与 `r1`（来自 `0x39440` 的 `mov r1,#0x1000`）比较，并做 64 位偏移加和/边界判断；属于**secure image 头（0x80 名字块 + 0x80 参数块 + 表）的合法性检查**，不是解密。
- `0x330ec` 的验证描述符（来自 `0x234ae` 一带）含 `[+4]=0x1c000000`（作 `r2` 传给 `0x39440`/`0x39f4c`）、`[+8]=0xb`、`[+0xc]=sb`、`[+0x10]="download"` 等；这些字段的确切语义仍待确认（`0x1c000000` 与 `0x3c000000` 两个地址在流程中的分工未完全厘清）。

### 3.10 仿真与补充检索（2027-01-01 补充）

- 本机装了 `unicorn 2.1.4`，用它单独仿真 xloader 里的地址换算函数 `0x240e8`（只映射 0x22000–0x62000 的映像与栈；`0x30f14` 日志函数用 hook 直接返回）：
  - `0xbfc20000` → `0xffc20000`；`0xbfc21000` → `0xffc21000`；
  - `0x60000000` → `0xe8000000`；
  - `0x23000` → `0xfff53000`（0x20000–0x4E000 区间减 0xd0000）；
  - `0x3c000000` / `0x100000` / `0x0` → `0`；
  - `0x1c000000` 走的是 `0x10000000–0x20000000` 区间分支，会读全局指针字面量 `0x4023f000` 指向的值（仿真未映射该地址）。
  - 说明 `0x240e8` 是一个“地址视图换算”函数（把输入 +0x40000000、-0x78000000、-0xd0000 等），不在其区间内的返回 0；并非通用转译。
- 扩大 PC 相对扫描后，仍只发现 5 个被直接引用的字符串：`vrl`、`fastboot`、`download`、`normalboot`、`x_s`。`uce`、`xloader`、`hisee_img`、`hisee_fs` 等字符串没有这种直接引用（可能在表/结构中带指针，待查）。
- 工程机 `/dev/block/by-name` 列表（只读）里**没有 xloader / uce 分区名**（有 `hisee_img`、`hisee_fs`、`hisee_encos`、`trustfirmware`、`teeos`、`hhee`、`vector`、`vrl`、`vrl_backup`、`fastboot`、`ddr_para`、`lowpower_para`、`batt_tp_para` 等），因此无法直接拿本机 xloader 分区和 Kirin-Tool 解出的 xloader 比对。

### 3.11 `0x238bc` 邮箱协议仿真 + 验证描述符字段修正（2027-01-01 补充）

- 用 unicorn 仿真 `0x238bc(0xffc20000, 0, 0x3c5fe000, 0, len=0x1000)`（把 `0xbdf30600` 页映射为全零，并在写入 `+0x230` bit0 时模拟硬件回写 `[base]|=1`），确认它做的事：
  1. `[base]=1`；`[base+0x220..0x22c]=a0..a3`；`[base+0x208]=[base+0x20c]=scaled_len`；`[base+0x21c]=((nblocks-1)<<16)|scaled_len`；`[base+0x230]=0xcff22000`，随后 `=0xcff22001`（置 bit0）；等 `[base]` bit0=1；`[base+0x230]=0`；`[base]=1`。
  2. `scaled_len` 的计算：从 `len` 开始，`while (len>=0x8000) { len>>=1; shift++ }`，`+0x208/+0x20c` 写最终的 `len`；`+0x21c = ((1<<shift)-1)<<16 | len`。仿真结果：len=0x1000 → +0x208=0x1000、+0x21c=0x1000；len=0x8000 → +0x208=0x4000、+0x21c=0x14000；len=0x20000 → +0x208=0x4000、+0x21c=0x74000。返回值原样返回 `a0`。
- 修正验证描述符（`0x230ec` 读 `[r4]`/`[r4+4]`/`[r4+8]`/`[r4+0xc]`/`[r4+0x10]`/`[r4+0x14]`）的字段值（按正确 `(addr+4)` 取字面量）：`{0x1c5fe000, 0x1c000000, 0xb, sb, "download", "fastboot"}`。注意最后一个字段是字符串 `"fastboot"`（此前未解析出来）。
- `0x1c5fe000` = `0x1c000000 + 0x5fe000`；同样的偏移 `0x5fe000` 也出现在第一次邮箱调用的 `a2`（`0x3c5fe000` = `0x3c000000 + 0x5fe000`）。`0x393ac` 会从 `r0` 指针起连调三次 `0x39fbc`（在 `r0+偏移` 处）解析三条 VRL 记录——所以 `0x1c5fe000` 处应是可解析的 secure-image/VRL 头指针。该布局的含义（0x1c000000 与 +0x5fe000 的关系）仍未完全确认。

### 3.12 正常启动镜像加载函数 `0x232fc` 的完整轮廓（2027-01-01 补充）

- 字面量（按 `(addr+4)` 取）进一步确认：`0x2333e`→`"vrl"`，`0x23344`→`"vrl_backup"`（r4 非 0 时用 backup）；`0x2338a` 与 `0x2339a` 的 `0x5fe000` 是大小上限；`0x23394` 的 `r2=0x5a5a0101` 是 VRL 校验的魔数/类型；`0x233cc`→`"fastboot"`。
- `0x2419c` 只是 `return *global`（一个全局/寄存器快照值）。函数里把它的 `&~0xfff` 与 `0x6280a000` 比较：相等时**跳过读 vrl**；否则读 `"vrl"`/`"vrl_backup"` 0x1000 到 `0xbfc20000`（失败返回 6）。
- `0x32f10` 是 VRL 校验：调 `0x393ac(sp)` 解析 VRL 头，取 `[sp+0x10]+0x5e` 的 `u16` 与 `(0x2419c 值)>>16` 比较，按 `r5` 魔数（`0x5a5a0101` 等）分支，经 `0x3d124`/`0x23a88` 比对哈希——`r3=0x5fe000` 即传入的大小上限。成功即 `[sp+0x1c]` 得到某个尺寸，后续与 `0x5fe000` 比较。
- `0x3bdfc` → `0x249e4`：读 `0x24800(0x244)` 的值并取 bit0（一个状态标志）；该标志决定走哪条加载路径：
  - 非 0 → 按 `0x8000` 分块读 `"fastboot"` 到 `0xbfc20000`，每块做 `0x240e8` + 邮箱（写 `0x3c000000+offset`），结束后做 `0x330ec` 验证；
  - 0 → 直接读 `"fastboot"` 到 `0x1c000000`，再走同一 `0x330ec` 验证（描述符为 `{0x1c5fe000, 0x1c000000, 0xb, sb, "download", "fastboot"}`）。
- `0x2419c` 的 `0x6280a000` 常量、`0x24800(0x244)` 状态位的含义尚未关联到具体硬件（可能是启动模式/安全启动状态寄存器）。

### 3.13 阶段结论（xloader 侧，2027-01-01）

已确定：
1. 这份 Kirin-Tool 810 xloader 明文 = secure image 容器的 0x1000 头块 + 明文 Thumb-2 ELF（装载 0x22000，入口 0x23154；PH3–PH8 段不在文件内）。容器头 magic `0xE291F358` 在 0x80/0x34C/0x618。
2. xloader 里**没有对称解密实现**：无 AES 字符串/S-box、无 SHA-256/SHA-1 常量、无 ARM 加密扩展指令、无 `smc`/`hvc`；代码里的 `svc` 都在数据区。验证相关代码只做 secure-image 头解析（0x3a0a0/0x39fbc/0x39f4c）、VRL 三记录解析（0x393ac）、VRL 校验（0x32f10，含 0x5a5a0101 魔数、硬件值比较、哈希比对）以及 `0x330ec` 的"sec verify"/"dbg verify"。
3. 读镜像走 `0x24bac`（按分区名找表 → 用 LBA/块大小换算 → 驱动读）；正常启动路径 `0x232fc` 读 `"vrl"`/`"vrl_backup"`（0x1000）与 `"fastboot"`（0x8000 分块），缓冲区 `0xbfc20000`；另一条路径直读 `0x1c000000`。
4. 每读完 vrl 与每个 fastboot 分块，会调 `0x238bc`：向 `0xbdf30600` 的寄存器/共享结构写 `a0..a3`、尺寸字段（+0x208/+0x20c/+0x21c，按 0x8000 二分缩放）与命令 `0xcff22000`（+0x230 置 bit0），轮询握手；参数含 `0x240e8(0xbfc20000)`（0xbfc20000→0xffc20000）、目标 `0x3c000000+offset`（fastboot-cma）。这看起来是把刚读入的块交给 boot 阶段的安全/处理引擎（候选：TEE/hisee/trusted_core/硬件引擎），再写到 fastboot-cma 之后做验证。
5. `0xbdf30600`/`0xcff22000` 常量不存在于 9.1.110 的内核、设备树、`hisee_img`（4 MiB，头 `inse2019-05-24…`，0x1000 后熵 7.95 密文）、`teeos`/`trustfirmware`/`secure_storage` 等 dump 中；Android 侧也没有对应引用。它们只属于 boot 阶段。
6. 与本机 9.1.1.110 的关系：by-name 里没有 `xloader`/`uce` 分区；零售 2.0.291 的 fastboot 分区 = 包内 FASTBOOT 去掉 0x1000 头块后的正文 + 0x1DAEC0 额外数据；9.1.1.110 的 fastboot 分区正文与 9.1.1.185 包内样本不同（版本不同，符合预期）。

未确定（受限于离线可得材料）：
- 邮箱 `0xbdf30600` 对应实体（hisee/TEE? trusted_core? 其它硬件引擎?）与命令 `0xcff22000` 的确切语义（是否解密、是否签名校验、是否仅是搬运/解压）。
- fastboot 密文的 AES 算法/工作模式与密钥来源（xloader 内没有密钥材料；可能在安全世界/efuse；需要 TEE 固件明文或设备侧实验）。
- `hisee_img`/`hisee_fs` 在启动链中的加载顺序与角色（xloader 里只出现在分区名表中，未见按名加载的引用）；`trustfirmware` 在 xloader 中完全没有出现。

### 3.14 与 710 xloader 的对比（2027-01-01 补充）

- `hisi710_xloader.bin`（147,472 B = 0x1000 头块 + 0x23010 ELF）：与 810 同样没有 AES S-box、SHA-256/SHA-1/MD5 常量；同样没有 `smc`/`hvc` 指令。它的验证链（`0x31dd0` → `0x31ce8`）里也找不到 810 那种以 `0x220..0x230` 寄存器块为特征的邮箱调用（710 里没有 `0xcff2xxxx` / `0xbdf3xxxx` 一类常量）。
- 710 的按名引用字符串比 810 多：`hibench_img`、`fastboot`、`download`、`xloader`、`normalboot`、`uce`、`x_s`、`patch`、`BOOTMAGICNUMBER!`、`vrl`、`vrl_backup` 以及下载模式提示串（810 用同样方式只解出 5 个名）。710 明确按名加载 `uce` 与 `xloader`。
- 这说明"没有本地对称解密、也不是 SMC"是 710 与 810 共有的设计——解密/处理仍由外部（硬件/安全实体）承担；810 的 `0xbdf30600` 邮箱是这一代可见的调用载体，710 走什么接口尚未定位。

### 3.15 外部资料对照（2027-01-01 检索）

- 看雪 / 52pojie：用多组关键词（麒麟810 xloader / 华为 fastboot 解密 / HUAWEI USB COM 1.0 / CVE-2021-22434 / RDLOCK / bootloader 解锁等）检索，**没有**找到针对 Kirin 810 xloader 解密或这条 `0xbdf30600` 邮箱接口的分析帖。命中的都是泛泛的解锁/刷机帖（如 52pojie 旧帖 816065 “绕开华为通道获取解锁码”、1119706 “短接进 COM1.0 怎么刷机”、2059099 荣耀 9 青春版变砖求助；2023 年 Nova6 root 帖里一句“麒麟990可以用漏洞解锁”）。→ 看雪/52pojie 这条路没有可用的现成资料。
- Hexacon 2022 的 HARA KIRIN 幻灯片（已下载到 `tools\work\hexacon2022-hara-kirin.pdf`，75 页，带文本层；页面渲染在 `tools\work\hexacon_pages\`）直接回答了关键问题：
  - 第 11 页 P30 Lite（Kirin 710）：Xloader **signed but not encrypted**，xmodem 漏洞可利用（下一阶段镜像基址未校验、内存 RWX）。
  - 第 12 页 P40 Lite（Kirin 810）：**Xloader is signed and encrypted**；同样受 xmodem 漏洞影响但需盲用；**“Decryption key no longer stored in fuses and is only accessible to the crypto engine”**；**“Firmware images are retrieved by using the device as an oracle”**。
  - 第 13 页 P40 Pro（Kirin 990）：signed、encrypted，但不受该 xmodem bug 影响；fastboot 分为 privileged/unprivileged 两部分。
  - 第 14 页：CVE-2021-22434 “Head Chunk Resend State Machine Confusion”（即我们用的 head 重发/pwn）；并提到可通过 LPMCU 的 Flash Patch and Breakpoint 单元 dump xloader。
  - 第 15 页 “Continuation of Execution”：打补丁→移除地址/长度检查、**关闭 decryption 和 signature verification**、把启动模式从 USB 改为 UFS、忽略 AVB 失败；把改过的 xloader 发给 BootROM 并通过覆盖返回地址强制执行，再把改过的 fastboot 发给 xloader。
  - 第 57/58 页（TEE，后续阶段）：GTask 做 “Decryption with a private key ‘derived’ from the provisioned key / Signature verification with a hardcoded public key”；PLATDRV 含 “crypto engine, secure element, fingerprint sensor”。
- TASZK 的 “How to Tame Your Unicorn”（BlackHat USA 2021）也提到：XMODEM 有状态且校验失败不重置状态；CVE-2021-22433（Unverified Data Lengths，BootROM 与 Xloader）、CVE-2021-22434（head chunk resend）、CVE-2021-22429（BootROM USB 栈溢出）。
- **新拿到的 Kirin 810 BootROM dump**（`https://raw.githubusercontent.com/Zenofex/SoC-BootROMs/main/hisilicon/kirin810.bootrom.bin`，53,248 B；由 kasnria001 在 PR #40 提交，称用 checkm30 与 xloader exploit dump 所得；保存在 `tools\work\kirin810.bootrom.bin`）里出现了**同一个邮箱函数**：BootROM 0x0B8 起的函数与 xloader 的 `0x238bc` 逐条对应——写 `0xbdf30600` 的 `+0x220..+0x22c`、长度缩放写 `+0x208/+0x20c/+0x21c`、写命令 `0xcff22000` 并置 bit0、等 `[base]` bit0、清命令再写 `[base]=1`，参数/开关位（`[sp+0x1c]` bit1 → wfe，bit2 → 跳转）也一致。BootROM 字符串有 `KEY PLATPROVISION KEY`、`SEB_SecureInit error.`、`SEB_FillCertPkg error=0x%x.`、`xloader verify error=0x%x.`、`secure_init error`、`secure_verification error`、`fp_efuse[%d]`、`efuse err`。
  - 说明：`0xbdf30600` 这套“邮箱” + `0xcff22000` 命令就是 BootROM 的 SEB（Secure Boot）库使用的**硬件加密引擎接口**，xloader 只是沿用了同一份接口代码；这与 Hexacon 所说“密钥只有 crypto engine 能访问”一致。
- 夏目贵志的 BootROM/下载模式博客：BootROM 用 **AES CTR 加密 + 签名校验**；内存映射 bootrom 0x0–0x10000、xloader 0x22000–0x50000、uce 0x60000000–0x60010000；下载协议查询块（0xCD）默认回 1 字节，并指出“可通过漏洞修改此部分代码然后用此块把设备内部解密后的数据返回主机”——即 oracle 思路；还提到 .APP 里 xloader 与 uce 合并（uce 头证书在 xloader 末尾）。

对本目标的含义：810 的 xloader 侧已经由公开资料印证——**不是 xloader 本地做对称解密，而是把数据交给 crypto engine（`0xbdf30600` 邮箱）处理；密钥不在 fuse、CPU 不可见**；“拿明文固件”的办法就是拿设备当 oracle（与本项目工具链的思路一致）。看雪/52pojie 没有现成文章，下一步若仍不碰设备，可转向分析已下载的 `kirin810.bootrom.bin`/相关 BootROM 资料（或确认是否有公开的信任固件明文）。

### 3.16 版本对应：10c（社区）是 EMUI 10.1.0，不是本机 9.1.1.110（2027-01-01 补充）

- Kirin-Tool 的 `loaders\hisi810\` 套件配套的 fastboot 版本串是 `Chipset-orlando10.1.0.(0HFD)_FASTBOOT`（EMUI 10.1.0，见 [2027-01-01-kirin-loader-unlock-analysis.md](2027-01-01-kirin-loader-unlock-analysis.md)），同一套件里的 xloader（**10c**）大概率也来自 10.1.0 固件。
- 本机 9.1.1.110 的 cmdline 是 `fastboot_version=Chipset-orlando9.1.1.(05BN)_FASTBOOT`，两者不是同一版本。
- 包内 XLOADER 条目对照（`UPDATE.APP` 条目从 0xC8 的 UPDATE 头之后开始算）：
  - **9185**：`XLOADER` = 208,896 B（0x33000）；三条 0x80 记录在 0/0x2CC/0x598，第二组记录在 0x29000，正文密文；
  - **h2**：`xloader` = 204,800 B（0x32000）；记录在 0/0x2CC/0x598，第二组在 0x28000；头块里**没有** `reserved for dieid`；正文密文；
  - **10c**：163,840 B（0x28000）：0x0–0xFFF secure-image 头块 + 0x1000 起 0x27000 的 Thumb-2 ELF（`e_entry=0x23154`）。
  - 头块对比：10c 的前 0x1000 与 9185 载荷的前 0x1000 **只差 298/4096 字节**（差异集中在 0x744–0x877），与 h2 的差 863/4096 且少了 `reserved for dieid`。也就是说容器头（名字/参数/IV 等）与 9.1 系列高度一致，但正文是密文，代码层面没法比较。
- 影响：前文 §3.1–§3.15 的 xloader 代码级结论（无本地 AES、VRL 校验、`0xbdf30600` 邮箱、`0x238bc` 等地址/结构）都来自 **10c**；**910** 的明文拿不到（本机 by-name 没有 xloader/uce 分区，9.1 包里的 XLOADER 是密文）。所以 9.1.1.110 的入口地址/函数偏移是否相同未验证；设计层面（同代、secure image 容器、crypto engine 邮箱）大概率一致，但只能算推断。
- 另外：COM1.0 实验是在零售 2.0.291 机（2GXDU19703060501）上做的，用的就是这套 10.1.0 loader；9.1.1.110 工程机（2GX0119327000432）没有跑过 COM1.0。

### 3.17 本机 9.1.1.110 的 xloader 原始区（sda）：910 / 910i / 9185（2027-01-01 补充）

- 本机 `/dev/block/by-name` 没有 xloader 分区；只读 dump 了裸 LUN `/dev/block/sda`（2 MiB，8:0）、`sdb`（2 MiB）、`sdc`（8 MiB）后确认 **xloader 区在 sda**（sdb/sdc 里没有 xloader 字样/魔数）。sda 里有：
  - 0x0：**910**（`xloader`，3 条 0x80 记录，payload 密文；到 0x29000 结束）；头块与 10c 差 297/4096 字节、与 9185 载荷头块差 294/4096，差异都集中在 0x744–0x877（签名/哈希区）；payload 与 9185 的从 0x1000 起就不同。
  - 0x29000：名字也是 `xloader` 的一组记录，头块与 `uce.bin` 匹配（= uce；本机差 295/4096）。
  - 0x40000 与 0x52000：两组 `xloader_inse` 记录；**0x41000 起是明文 ELF**（**910i**，0x11000 字节，到 0x52000 结束，`e_entry=0x23154`，Build date `Mar 26 2019 04:10:11`；字符串含 `hisee_boot`、`hisee_read_ddr`、`hisee_read_ram`、`hisee_write_ram`、`hisee_cmd_mailbox_send`、`inse_ipc_msg_process`、`hisee_img`、`hisee_power_up`、`hisee_get_lcs_flag`、`hisee chiptest xloader ok`、`sec verify`）。它没有 0xbdf30600 / 0xcff22000 / 0xbfc20000 / 0x5a5a0101 / 0x5fe000 常量，有 1 处 SHA-256 K（0x428a2f98），13 处 0x6280a000，`smc`/`hvc` 0 条、`svc` 2 条。
- 与 **10c** 对比：910i 的 ELF 0x11000 对 0x27000；PH1 filesz 0xD7E8 对 0x215D4；PH3 vaddr 0x6000C000 对 0x6000D000；构建日期 2019-03-26 对 2021-10-25。即 910i 与 10c **不是同一份**；"小版本差异不大"在代码层面不能直接假定（至少 inSE 变体差很多）。
- **910** 密文仍然解不开（只有头块，和一个明文 inSE 变体 910i 可用）；910i 是否就是本机正常启动所用的那份，还没确认（bootrom 选哪一组记录未查）。dump 存在 `tools\work\eng91_recon\raw_sda.bin`、`xloader_inse_2019.bin`。
- **inSE** = integrated Secure Element，华为把安全芯片集成进 SoC 的方案（金融级安全单元；麒麟 960 起，EMVCo 认证；见华为 EMUI 11 安全技术白皮书）。`xloader_inse`（910i）里那一串 `hisee_boot`、`hisee_power_up`、`hisee_cmd_mailbox_send`、`hisee_get_lcs_flag`、`inse_ipc_msg_process`、`inse_shutdown_swipe_*` 说明它是**负责 inSE/HISEE 那一套的 xloader 变体**。对照 **10c**：**没有** `hisee_boot`/`inse_` 字符串（只有 `hisee_img`/`hisee_fs` 分区名）→ 大概是不带 inSE 的另一个变体。
- **910（本机 sda）vs 9185（包内 XLOADER）对比**：
  - 头块差 294/4096 字节（只在 0x744–0x877 签名/哈希区）；名字/参数/IV/记录布局一致；
  - xloader 记录组两边都是 0x29000（payload 0x28000）；两边紧接着在 0x29000 处都有一组名字为 `xloader`、头与 `uce.bin` 匹配的记录（本机差 295、包里差 294）——即 xloader 与 uce 打包在一起，与博客说法一致；
  - 密文 payload 从 0x1000 起就不同 → 不能证明代码相同（可能是版本不同，也可能是 die-id 绑定/每台设备封一次），也**不能**拿 9.1.1.185 的 XLOADER 当 9.1.1.110 的代码用；
  - 10c 的记录组是 0x28000（payload 0x27000），比 9.1 系列小 0x1000，确实不是同一版。

## 4. 产物

| 路径 | 内容 |
|---|---|
| `tools\work\eng91_recon\checklock.c` / `checklock` | 只读调用 `check_Bootloader_Lock()` 的 ARM64 小程序（NDK 编译） |
| `tools\work\kt_dec\hisi810_xloader.bin` / `hisi810_uce.bin` | 10c（社区 10.x）xloader / uce 明文 |
| `tools\work\eng91_recon\raw_sda.bin` / `raw_sdb.bin` / `raw_sdc.bin` | 工程机裸 LUN dump（只读）；xloader 区在 sda |
| `tools\work\xloader_inse_2019.bin` | 910i（`xloader_inse`，build 2019-03-26）明文 ELF |
| `tools\work\kirin810.bootrom.bin` | 公开的 Kirin 810 BootROM dump（Zenofex/SoC-BootROMs） |
| `tools\work\hexacon2022-hara-kirin.pdf` / `hexacon_pages\` | Hexacon 2022 HARA KIRIN 幻灯片（含文本层）与渲染页 |
| `tools\work\eng91_recon\dts_dump.bin` / `hisee_img_dump.bin` | dts 分区与 hisee_img 的只读 dump |
| `tools\work\eng91_recon\update-binary-9.1.bin` / `update-binary-2.0.291.bin` | 从 base 包提取的 update-binary（分析用） |
| `tools\work\eng91_recon\libBootloaderOeminfo.so` / `liboeminfo.so` | 从设备拉下的库（分析用） |

## 5. 结论摘要

- oeminfo 0x5f 不存在，防盗窃 bootloader lock 接口当前无值可读，也没有发现可用杠杆。
- 810 xloader 是明文 Thumb-2 代码，本地做 VRL/证书签名校验（efuse 公钥哈希），没有对称解密实现；fastboot 密文的具体解密者仍需后续确认（可能是 TEE/hisee）。
- Android 侧的 TEE 接口存在（`ILibteecGlobal`），但 ROM 里没有暴露 secboot/fastboot 解密相关的 TA 客户端；暂无可直接调用的解密 oracle。
