# COM1.0 加载链与救砖

COM1.0（设备管理器中显示为 `HUAWEI USB COM 1.0`）是 BootROM 的串口下载模式。通过它可以把 xloader、uce 和 fastboot 依次加载到内存中运行，得到一个不依赖设备上已安装固件的 board fastboot。本研究用它完成了两件事：在 board fastboot 中测试 OEM 命令和临时解锁状态，以及在 fastboot 分区被写坏后恢复设备。

相关的工具、驱动和照片在仓库的 `savior/` 目录，操作说明见 [savior/README.md](../savior/README.md)。

## 硬件条件

- **工程线**：本机 eFuse 已熔断，普通短接不会让 BootROM 枚举 COM1.0。需要使用带 10k 电阻的工程线，本研究使用的是 HW 菊花三代转接头，拨到最右侧一档（绿灯位置）。不同批次产品的档位可能不同，以实物标识为准。
- **测试点**：主板上的一个圆形金色触点，位于摄像头连接器附近，需要与屏蔽罩（地）短接。
- **驱动**：`hw_usbvcom.inf`，匹配 `USB\VID_12D1&PID_3609`，在 `savior/driver/usbcom10_ext/` 中。设备显示为 `USB SER` 说明驱动尚未安装。

![左：测试点短接位置；中：三代工程转接头；右：顺序错误时出现的"无法识别的 USB 设备"](../savior/images/side_by_side.png)

## 进入 COM1.0 的步骤

顺序错误时会出现"无法识别的 USB 设备"。经过多次验证的步骤如下：

1. 断开电池，让设备完全断电。
2. 用镊子把测试点短接到地并保持，然后依次把工程线接到手机和电脑。
3. 设备管理器出现 `HUAWEI USB COM 1.0` 后松开镊子。
4. 发送 null 数据包（见下文），收到 ACK 后接回电池。
5. 从电脑一端拔下工程线，等待至少 5 秒。
6. 再次短接测试点并保持，把工程线插回电脑。
7. 开始传输 xloader、pwn、uce、fastboot。
8. 屏幕出现 `PHONE Unlocked` 后，拔掉工程线两端，换普通 USB 线，此时 `fastboot devices` 显示 `18D1:D00D Android Bootloader Interface`。

几点说明：断开电池的目的是确保设备完全关机并清除异常状态；null 完成之后必须保持电池连接，否则 xloader 会停在电池检测阶段（日志显示 `no bat,st!` 或 `no charger,shut!`），之后设备不再响应；第 5、6 步的物理拔插是必要的，仅重新打开串口时 xloader 不会应答。

## 串口协议

串口参数为 115200 波特，不启用流控，读写超时均为 2 秒。不要设置 DTR 和 RTS，否则写入会超时。

帧格式是 HiSilicon IDT 对 XMODEM 的变体：

```
head : FE 00 FF 01 | len(4,BE) | addr(4,BE) | crc16(2,BE)
data : DA | seq | ~seq | payload(<=1024) | crc16(2,BE)
tail : ED | seq | ~seq | crc16(2,BE)
CRC16 : 多项式 0x1021，初值 0（标准 XMODEM CRC）
ACK = 0xAA，NAK = 0x55，地址或长度错误 = 0x07
```

写入 data 帧时需要分块：一次写入 1029 字节会导致部分写入并超时。每次写入 64 字节后等待 4 毫秒，写完整帧后再读取 1 字节 ACK。

## 加载流程

| 步骤 | 操作 | 地址 / 长度 |
|---|---|---|
| 1 | 发送 null：`head(0x22000, 0)`，收到 0xAA 后发送 `tail(seq=1)` | 0x22000，长度 0 |
| 2 | 物理拔插（电脑端） | — |
| 3 | 发送 xloader：`head(0x22000, 163840)`，等待 2 秒后发送 160 帧，不发送 tail | 0x22000 |
| 4 | head-resend 漏洞（见下） | — |
| 5 | 发送 uce：`head(0x60000000, 53248)`，52 帧，然后 tail | 0x60000000 |
| 6 | 发送 fastboot：`head(0x1C000000, 3044352)`，2973 帧，然后 tail | 0x1C000000 |

null 的长度为 0 或 1 字节（[Kirin-Tool](https://github.com/kethily-daniel/Kirin-Tool) 的 `null.bin` 内容为 `0x00`）效果相同。

### head-resend 漏洞

BootROM 在收到地址非法的 head 时不会清除已接收的数据，重新发送 head 可以覆盖栈上的返回地址。本机的利用序列如下（Kirin 710 上的同类漏洞见 [PotatoNV](https://github.com/mashed-potatoes/PotatoNV) 项目的文档）：

```
head(0x22000, 4)   期望 0xAA
head(0x4DBC8, 4)   期望 0x07（地址非法，触发 resend）
data(seq=1, 0x23155 小端 4 字节)   期望 0xAA
tail(seq=2)
```

0x4DBC8 是 BootROM 的栈槽，等于 SP（0x4DBFC）减 0x34，与 Kirin 710 上的同类偏移规律一致，已用 BootROM dump 验证。0x23155 是 xloader 的入口地址（ELF `e_entry` 0x23154 加 Thumb 位）。这一步把执行流重定向到已经加载的 xloader，之后设备才会接受 uce 和 fastboot。

## 救砖实例：fastboot 分区写坏后的恢复

研究中曾用 root 权限通过 `dd` 把来源不明的 fastboot 镜像写入 `fastboot` 分区，写入后设备完全无法启动：没有显示，adb 和 fastboot 都无响应。原因是 bootloader 对该分区的镜像做签名校验，校验不通过就拒绝启动。

恢复过程中各种镜像的写入结果如下：

| 写入的镜像 | 结果 |
|---|---|
| 用 `dd` 备份的完整 `fastboot` 分区（12,582,912 字节） | `image verification error` |
| 去除填充后的同一备份（5,185,536 字节） | `image verification error` |
| [Kirin-Tool](https://github.com/kethily-daniel/Kirin-Tool) 的 `pack_fastboot_payload.bin`（5,193,728 字节） | `image verification error` |
| 备份的 `vbmeta` | `image verification error` |
| 备份的 `misc` | OKAY |
| 从 HarmonyOS 2.0.291 组合包 `UPDATE.APP` 中提取的 FASTBOOT 镜像（3,252,544 字节） | OKAY，重启后正常进入系统 |

成功写入的镜像是 `UPDATE.APP` 中 FASTBOOT 条目的原始内容（容器头加 payload），其 SHA256 为 `be818cb0618a838130480c47075418f427818db811d9a3768f1154c819231142`。

这个结果说明，**对受保护分区做 `dd` 备份没有恢复价值**：备份的内容无法通过签名校验，能通过校验的只有与设备匹配的官方镜像。需要恢复时应准备对应版本的官方固件包并从中提取镜像。

## 救砖实例二：EMUI 9.1 直刷失败后的恢复（2026-12-31）

2026-12-31 先以同一套加载链与 2.0.291 完整包做同版本全量预演，确认恢复通道可用；随后通过 COM1.0 的临时 FB 解锁，用 Full OTA 方式直刷 EMUI 9.1（9.1 ptable、Base/Cust/Preload 共 44 条；9.1 包不含 `vrl`，另写了工程机 9.1 的 `vrl` / `vrl_backup` 对）。刷完后设备**黑屏，无 eRecovery，无 fastboot 枚举**，按键无反应——降级失败。

恢复过程：

1. 重新进入 COM1.0 并加载 board fastboot。期间多次出现"上传全部 ACK、`ALL_UPLOADED`，但 `fastboot devices` 始终为空"；当时电池连接松动。**电池接牢、重新进入干净 COM1.0** 后重跑加载脚本，`ALL_UPLOADED` 后换普通 USB 线，`fastboot devices` 立即出现设备（`FB LockState: UNLOCKED`、`USER LockState: LOCKED`、`oem ktoolver` → `Kirin-Tool verify OK`）。
2. `fullota_flash.py --flash` 回刷完整 2.0.291：**49 条 / 6,493,276,104 B，全部 rc=0**。
3. `fastboot flash vrl` / `flash vrl_backup` 写回原厂 VRL 对（各 524,288 B，SHA256 `ada61b7b…cf1ff`，Writing OKAY 两次）。
4. `fastboot reboot` → eRecovery → 清理（卡第一屏或卡 recovery 时强制重启重试，不要求一次走完）→ 正常启动。
5. ADB 验证：`SEA-AL00 2.0.0.291(C00E230R6P3)`、Android 10、`verifiedbootstate=green`、`flash.locked=1`、`sys.boot_completed=1`。

注意：

其一，**本次恢复的整个刷写过程手机屏幕始终黑屏，这不符合 board fastboot 的正常表现**：按"进入 COM1.0 的步骤"第 8 步，加载成功后屏幕应显示 Kirin-Tool 的猫猫、`PHONE Unlocked` 和仓库链接。  
本次屏幕虽然未点亮，但电脑端有 USB 插入提示音、`fastboot devices` 持续可见、刷写逐项 OKAY，说明 board fastboot 实际在运行。屏幕未点亮发生在写入 9.1 ptable 重分区之后，原因未查明（可能与重分区影响显示参数读取有关，未验证）。  
因此，屏幕不亮时应以电脑端的 USB 枚举与命令应答判断成败，而不是屏幕。

其二，失败窗口内试过 HUT（Huawei-Unlock-Tool）的另一条加载链，同样上传完成后没有 fastboot。原因之一是现有公开方案（含 HUT）都没有考虑熔断机上 null 之后需要物理拔插一次这一步，只有本仓库的脚本带；HUT 即使连上也会写 nvme `FBLOCK=1`，不要使用。全过程详见 [appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md](appendix/2026-12-31-emui91-downgrade-failure-and-rescue.md)。
