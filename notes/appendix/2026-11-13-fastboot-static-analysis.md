# SEA-AL00 102.0.0.291 零售 FASTBOOT 镜像静态分析报告

> 原始报告，未经改写。其中引用的分析脚本和中间文件不在本仓库中；整理后的结论见 `../02-security-architecture.md` 和 `../04-bootloader-unlock.md`。

**English abstract.** The `FASTBOOT` payload in the retail 102.0.0.291 package (both the Product
Combination dload split and the retail full-OTA split) is **not a fastboot ELF and not a compressed
container**: it is a HiSilicon *secure image* container whose body is **encrypted** (per-4 KiB entropy
7.94–7.97 bit/byte, uniform byte histogram, zero container magics, all zlib/deflate/gzip/lzma/bz2
attempts fail, no ECB block aliasing). Only three ~0x80-byte plaintext header records exist per image.
Consequently **no fastboot command strings and no command dispatch table can be recovered**, so Q1 and
Q2 cannot be answered by static string analysis of this image — and no decompression/decryption key is
present anywhere in the package (the updater's own code calls the on-device `hisi_sec_image_update`
path, i.e. decryption/verification happens in the secure world). A *positive* side finding for Q2: the
retail updater binary in the same package does contain a `change_to_usb_dload_mode` path and a USB
handshake with an `UnlockCode` field, so the software personality-switch machinery exists in the
retail software stack — just not in the (opaque) bootloader image.

分析日期：2026-11-13 ／ 全程离线，未连接设备，未执行任何第三方 exe，未修改 `firmware_analysis\` 下任何文件。

---

## 1. 结论（先说答案）

### Q1：零售 fastboot 里还有没有 `oem unlock` 命令路径？

**静态分析无法回答——不是因为"没找到"，而是因为镜像正文是密文，本来就没有任何字符串可找。**

- `FASTBOOT` 载荷 3,252,544 B（组合包）/ 3,248,384 B（零售全量包）中，**明文字符串总数 = 3 条**，
  全部位于容器头（`fastboot` × 3，偏移 28 / 744 / 1460），**没有任何 ELF / 代码 / 字符串表**。
- 因此既不能"确认存在"，也不能"确认不存在"。「在整个镜像里扫不到 `oem`/`unlock`」这句话在
  密文镜像上没有证据价值——扫 3.25 MB 随机数同样扫不到。
- **可以确定的间接事实**（三条，都比字符串更硬）：
  1. 该镜像的格式是 **die-id 绑定 + 加密 + 签名的 secure image**（`reserved for dieid` 字段、
     per-image IV、`hisi_sec_image_update` 写入路径）。锁定状态下 `fastboot flash fastboot …`
     会被验签链拒绝，**换任何镜像（包括所谓工程版）都要过签名这一关**，这与它内部有没有
     `oem unlock` 处理函数是两件独立的事。
  2. 同包内的零售升级程序（`update-binary`）里同时存在
     `reset fastboot lock state to locked success|fail`、`reset user lock state to locked`、
     `reset_userlock_locked`、`HwFbLockInitFn`、`clean_lock_status`、
     `the device is locked,can not operate the flag of tag file`——
     即**零售软件栈的职责之一就是把 BL 锁状态重置回 locked**。
  3. 设备实测 `fastboot oem unlock <code>` → `FAILED (remote: 'invalid command')`，
     这是对"144 字节命令表里没有 `oem unlock` 项"的直接黑盒证据，比静态字符串更强。
- 结论：**Q1 应由设备侧黑盒证据（invalid command）来定案；本包无法提供可引用的静态证据。**

### Q2：零售 fastboot 里还有没有 USB 人格切换（EP0/SCSI 厂商命令 / "切 update 模式"）处理？

**对 fastboot 镜像本身：同样无法回答（正文密文）。但对"机制是否还在零售软件栈里"：有正面证据。**

- `FASTBOOT`/`XLOADER` 载荷的明文只有 0x80 B 头 + 0x80 B 加密参数区 + 密文，**无机型切换相关字符串**。
- 同包的 `META-INF/com/google/android/update-binary`（3,612,168 B，从内层 zip 流式读取，未整包解压）里
  存在完整的"切 USB dload 模式"路径：
  - `change_to_usb_dload_mode`
  - `success change to usb dload mode,port name:%s`
  - `check_usb_update_port`
  - `Handshake success,nv_item_index:%.4X` / `handshake_cmd`
  - `UnlockCode      :%s`
  - `read_from_com_port` / `SetUsbUpdateStarted` / `UsbOtaUpdatePipe start`
  - `/usb/dload/update_sd_base.zip`、`/usb/dload/update_sd.zip`、`/usb/dload/update_sd_vendor.zip`
- 2016 驱动包侧（`hw_ctrlfakedev.inf`，即 brief 里那份 INF）确认：
  `;for switch to diag prot in manufature` + `USB\SWITCH_MASS_STORAGE` 硬件 ID，
  把 PID 1051/1053/1062–1083 绑定成"虚拟 COM 口"。
- 结论：**"软件切 USB 人格"这条链路在零售固件的用户态/主机侧是活的**；它不可能靠改 fastboot
  镜像来激活，但意味着"不拆机把设备踢进 1.0/dload 口"在原理上仍有软件接口可打——
  需要的是**在设备侧能触发 `change_to_usb_dload_mode` 的入口**（recovery/updater 侧），
  而不是 bootloader 里的命令表。

---

## 2. 镜像来源（可复核）

未重新解包 5 GB zip：以下偏移与长度来自父 agent 已落盘的产物，我用独立脚本重新解析 `UPDATE.APP`
条目头并交叉校验（`SHA256RSA` 与 `FASTBOOT` 双向一致，见 §3）。

| 项 | 值 |
|---|---|
| 外层包 | `Huawei_Nova_5_SEA-AL00_102.0.0.291_…_05015WNJ_Dload.zip`，5,422,766,759 B |
| 内层 split | `…/Firmware/dload/update_sd_base.zip`，**stored**（method 0），绝对偏移 **1309**，4,471,340,553 B |
| 内层 `UPDATE.APP` | 5,459,215,196 B，**deflate**（method 8），压缩后 4,469,427,551 B |
| `FASTBOOT` 条目 | header_offset **742608**，header_length **1688**，payload 起点 **744296**，size **3,252,544**，结束 3,996,840 |
| 紧随其后 | `BOOT` header_offset 3996840（**正好等于** FASTBOOT 结束位置 ⇒ 偏移自洽） |
| `XLOADER` 条目 | header_offset **537608**，header_length **198**，payload 起点 **537806**，size **204,800**，结束 742,606，补 2 B 对齐到 742,608 |
| 产物 | `fastboot_analysis\fastboot_payload.bin`（sha256 `be818cb0618a8381…`）、`xloader_payload.bin`（`93af887f76b4013d…`） |
| 零售全量包对照 | `retail\fastboot_payload.bin` 3,248,384 B，sha256 `5dcbc780296d1d05…` |

载荷**未压缩**（`UPDATE.APP` 的 deflate 只作用于外层 zip），也没有额外对齐/填充：payload 直接就是镜像。

## 3. `UPDATE.APP` 条目格式（复核结论）

```
+0x00  u32  magic = 0x55AA5AA5          （字节序 55 aa 5a a5）
+0x04  u32  header_length               （可变长，FASTBOOT=1688，XLOADER=198）
+0x08  u32  type = 1
+0x0C  char build_tag[8]  = "HW7x27\0"
+0x18  u32  payload_size                ★ 与 JSON 中 size 完全一致
+0x1C  char build_date[20] "2023.01.19"
+0x2C  char build_time[20] "22.44.38"
+0x3C  char entry_name[32] "FASTBOOT"
+0x5C  …    变长区（FASTBOOT 条目在 +0x60 之后是高熵签名块）
payload_start = header_offset + header_length
next_header   = payload_start + payload_size + (0..3 字节 4 对齐填充)
```

`XLOADER`：742,606 → 补 2 → 742,608 = `FASTBOOT` 的 header_offset，**偏移链完全闭合**，
说明 payload 起点/长度计算无误（不存在"少读/多读 header"的错位）。

## 4. `FASTBOOT` 载荷是什么（Q1/Q2 卡住的根因）

### 4.1 判定：HiSilicon secure image 容器，正文加密

`fastboot_payload.bin` 开头 0x1A0 字节：

```
000000 00 00 00 00 00 00 00 00 01 00 00 00 01 00 00 00  ................
000010 00 00 00 00 00 00 00 00 00 00 00 00 66 61 73 74  ............fast
000020 62 6f 6f 74 00 00 00 00 00 00 00 00 00 00 00 00  boot............
000040 72 76 65 64 20 66 6f 72 20 64 69 65 69 64 00 00  rved for dieid..
000060 72 65 73 65 72 76 65 64 00 00 00 00 00 00 00 00  reserved........
000080 58 f3 91 e2 00 00 01 00 73 00 00 00 02 01 02 00  X.......s.......
0000A0 ab f8 a3 64 31 26 e3 e5 28 c7 22 73 15 24 fb 45  ...d1&..(."s.$.E   ← 密文开始
```

- `0x00–0x7F` = **明文头**：`1,1` 版本字、name=`fastboot`、`reserved for dieid`（DIE ID 占位串）、`reserved`。
- `0x80–0x8F` = **加密参数**：magic `0xE291F358`、`0x00010000`、`0x73`、`0x00020102`。
- `0x90–0x9F` = **16 字节 per-image 值（IV/盐）**：`e9b6daabdbacda1ade72807449231b2f`。
- `0xA0 → EOF` = 高熵正文。

### 4.2 为什么判定"加密"而不是"压缩"（六项独立测试，全部通过）

| 测试 | 结果 | 判定 |
|---|---|---|
| 每 4 KiB 熵 | 首块 4.378（明文头），其余 **7.954–7.967**，795 块中仅 1 块 < 7.0 | 均匀随机 |
| 字节直方图 | 256 个值全覆盖，χ² 落在均匀分布区间 | 无冗余 |
| 容器魔数扫描 | ELF / ANDROID! / LZ4(frame+legacy) / LZMA / gzip / bzip2 / zstd / dtb / uImage / GPT **全部 0 命中** | 无容器 |
| 解压尝试 | 4 个文件 × 11 个起始偏移（0, 0x40, 0x80, 0x90, 0xA0, 0xC0, 0x100, 0x200, 0x400, 0x1000, 0x10000）× 5 种解码器（zlib / raw-deflate / gzip / lzma / bz2）＝ **0 次成功** | 非压缩 |
| ECB 别名测试 | 20.3 万个 16 B 块中，重复块只有 **16 个 0 字节**（125 次，属头/尾对齐填充），其余全唯一 | 非 ECB，无已知明文攻击面 |
| 明文比例 | 3.25 MB 中明文 ≈ 0x200 B（3 条 0x80 头 + 参数区） | 其余全密文 |

`XLOADER` 同构（204,800 B，中位熵 7.954，尾部 4 KiB 为**明文零填充**，故最小值 0.0）。

### 4.3 容器结构（新细节，纠正"每条记录 0x80 字节"的说法）

同一份镜像里是**多段（多条 header record）**，而不是"每 0x80 字节一段"：

| 文件 | header 起点 | name | magic | 参数（u32） | IV |
|---|---|---|---|---|---|
| fastboot | 0x000 | fastboot | 0xE291F358 | 0x10000 / 0x73 / 0x20102 | `e9b6…1b2f` |
| fastboot | 0x2CC | fastboot | 0xE291F358 | 0x10000 / 0x73 / 0x20102 | `c8f1…eb2f` |
| fastboot | 0x5A0 | fastboot | **0x00010077** | **0x501FF / 0x168B12D1** / 0xB16B3F81 | `774a…ea0e` |
| xloader | 0x000 / 0x2CC | xloader | 0xE291F358 | 同上 | 同上（与 fastboot 前两段**逐字节相同**） |
| xloader | 0x28000 / 0x282CC | xloader | 0xE291F358 | 同上 | 同上（第二组，= 160 KiB 边界） |

- 3 条记录在 fastboot 中位于 `0x0 / 0x2CC / 0x5A0`（步长 **716 B**），xloader 中为两组各 2 条。
- 第 3 条记录的参数区第一、二个字不同，且 `0x168B12D1` 里低半字 **0x12D1 = 华为 USB VID**，
  高半字 0x168B 可能是 PID。**这只是一个待验证线索，不作为结论**（该处是加密参数区，字段语义未知）。
- `sec_xloader_header`（zip 内单独条目，4096 B）**逐字节等于 `xloader_payload[:4096]`** —
  它不是密钥，就是 xloader 镜像的前 4 KiB 头块。

## 5. Q1 相关：`oem` / lock 相关字符串

### 5.1 在 `fastboot_payload.bin` 中

| 关键词 | 命中 |
|---|---|
| `oem unlock` / `oem ` / `unlock` / `Unlock` | **0**（ASCII 与 UTF-16LE 均为 0） |
| `invalid command` / `unknown command` | **0** |
| `getvar` / `flash` / `erase` / `reboot` / `format` / `boot` | **0** |
| `fastboot` | 3（仅容器头 name 字段：28 / 744 / 1460） |

⚠ 上表"0 命中"**不能**作为"命令不存在"的证据（密文）。

### 5.2 在同包 `update-binary` 中（明文，可引用）

```
reset fastboot lock state to locked success     @0x9ab0
reset fastboot lock state to locked fail        @0x2cb46
reset user lock state to locked success
reset_userlock_locked
HwFbLockInitFn
clean_lock_status          hisi_sec_image_update
"…:the device is locked,can not operate the flag of tag file"
"…:unlock device cmd:"                          @0x15dd9
"…:UnlockCode      :%s"     handshake_cmd        @0x21bdd
```

这些都是**主机/升级器侧**的逻辑（负责把锁状态重置为 locked、在 USB 握手时收发 UnlockCode），
不是 bootloader 的命令表。

## 6. 能恢复的 fastboot 命令名 / 命令分派表

**没有。** 命令分派表（`{name_ptr, func_ptr}[]`）位于 ELF 的 `.rodata`，被整体加密；
镜像中不存在任何明文指针表，也没有可定位的 `getvar`/`flash` 等名字串。
因此在 Q1 上，"读命令表"这条路在 102.0.0.291 的零售包里**物理上不可用**。

## 7. USB PID / 模式切换常量

| 来源 | 内容 |
|---|---|
| `hw_ctrlfakedev.inf`（2016，UTF-8） | 19 个 PID：`1032 1033 1051 1053 105A 1062 1063 1064 1065 1073 1074 1075 1076 1077 1078 1079 107A 1082 1083`（VID 12D1）；注释 `;for switch to diag prot in manufature`；硬件 ID `USB\SWITCH_MASS_STORAGE`、`USB\VID_12D1&Subclass_ff&Prot_00` |
| 驱动 release notes（2.01.02.00, 2016-07-12） | "Change the filter driver to solve the problem that mass_storage need load different driver in different mode"；"Add VID_18d1&PID_4EE9&MI_02 for adb in midi mode" |
| `fastboot_payload.bin` | 无 PID 表；仅第 3 条记录的参数区出现 `12D1`（Huawei VID）与 `168B`（待验证） |
| `update-binary` | `change_to_usb_dload_mode`、`port name:%s`、`/dev/at_usb0`、`/usb/dload/*.zip` |

## 8. 未能确定的部分及原因

1. **fastboot 里的命令表内容 / 是否仍有 `oem unlock` 处理函数** —— 正文 AES 级密文；密钥不在包内
   （升级器只调用设备侧 `hisi_sec_image_update`），离线无解。
2. **USB 人格切换是否在 bootloader 内实现** —— 同上。只能确认用户态/主机侧存在该能力。
3. **两条记录之间 716 B 步长的语义、第 3 条记录 `0x168B12D1` 的含义** —— 无公开格式文档，
   且该区段字段名不在镜像内（head 里没有字段名表）。
4. **`retail` 与 `dload` 两份 fastboot 是否同一镜像** —— 不同：3,248,384 vs 3,252,544 B，
   头部 0x00–0x100 相同，0x1000 处已不同。同一 fastboot 分区的两个构建。
5. **工程版（9.1.1）fastboot 是否含残留 unlock 代码** —— 本机没有该包，无法核对；
   且即便拿到，若同样是 secure image 也一样是密文。

## 9. 若要把 Q1/Q2 做实，建议的下一步（按性价比）

1. **设备侧黑盒**（最硬）：`fastboot oem unlock` 已被证明 invalid command；再补
   `fastboot oem ?` / `fastboot getvar all` / `fastboot oem device-info` 的记录，以及
   `fastboot flash fastboot <任意镜像>` 的报错文本（区分"未授权/验签失败"与"分区不存在"）。
2. **找未加密的同版本 fastboot**：例如维修用 `fastboot.img`（工程/售后单刷包，非 dload 组合包），
   或其它机型同代包。只要拿到明文 ELF，Q1/Q2 就是 10 分钟的 strings + 表扫描。
3. **抓 USB 描述符**：在设备进入 dload/1.0 口时用 USBPcap 记录 `GET_DESCRIPTOR` 与厂商请求
   （bmRequestType 0x40/0xC0 或 SCSI CDB），即可判定 EP0/SCSI 切换是否仍被固件接受——
   这比静态分析更直接回答 Q2。
4. 若要继续静态路线：需要 HiSilicon secure image 的解密实现（UPT/`hisi_sec_image_update`
   对应的 TEE 实现），离线不可得。

---

## 附：复核脚本

- `fastboot_analysis\verify_payloads.py` —— 熵/明文/解压/魔数/ECB/两份副本差异（本报告 §4.2 全部数据）
- `fastboot_analysis\probe2.py` —— 头部记录布局、两份副本分歧点、header 副本位置
- `fastboot_analysis\probe3.py` —— 每条记录的加密参数/IV、重复块、`sec_xloader_header`、`update-binary` 流式读取与关键词
- `fastboot_analysis\probe7.py` —— 驱动 INF 的 PID 表与 release notes
- `fastboot_analysis\step7_gpt.py` —— 明文 GPT 解析（78 个分区）

GPT 复核：78 项（索引 0–77）；`fastboot` = LBA **1036288–1060863**（24,576 扇区 = **12 MiB**）；
`bl2` = 462848–471039（4 MiB）；**GPT 中没有 `xloader` 分区**（其镜像经 `sec_xloader_header` 单独写入）。
