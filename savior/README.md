# savior/ — COM1.0 工具与救砖

本目录存放通过 COM1.0 加载 bootloader 所需的工具、配置、驱动和参考照片。COM1.0 加载链的原理和操作步骤见 [notes/03-com10-rescue.md](../notes/03-com10-rescue.md)。

设备（nova 5 `SEA-AL00`，Kirin 810）的 eFuse 已熔断，普通短接测试点不会让 BootROM 枚举 `HUAWEI USB COM 1.0`，必须使用带 10k 电阻的工程线。

## 目录内容

| 路径 | 内容 |
|---|---|
| `com10/Kirin-Tool/` | Kirin-Tool 的源码（含本机使用的 Reconnect 补丁）和编译产物（`Kirin-Tool.exe`、`Kirin-Tool.dll`、`fastboot` 工具）。`bin/.../loaders/*.ktl` 镜像不随仓库提供。 |
| `com10/hisi-idt/` | hisi-idt，用 Python 实现的 VCOM/IDT 工具，包含 `main.py`、`imageflasher.py`、`fastbootflasher.py` 和 `idtconfig.py`。 |
| `com10/configs/hisi810_pack/` | `hisi810` bootloader 包的 `manifest.xml`。 |
| `com10/configs/kirin810_unlock/` | HUA Tools 中 `KIRIN 810.xml` 和三个 `*_crc.img` 校验文件。 |
| `driver/` | COM1.0 驱动 `usbcom10_ext`、驱动安装包，以及一份驱动异常时的修复说明。 |
| `images/` | 测试点位置、三代工程线、10k 电阻和连接顺序错误时的设备管理器截图。 |

目录名使用 `com10` 而不是 `com1.0`，因为 Windows 把 `COM1` 开头的名称当作保留的串口设备名。

## 镜像来源

bootloader 镜像不随仓库提供，需要时按以下来源准备：

| 镜像 | 来源 |
|---|---|
| `hisi810_pack` 的 `xloader.img`、`uce.img`、`fastboot.img`、`nvme.img` | GitHub 仓库 `werasik2aa/UnlockedHuaweiBootloader` 中的 `hisi810.zip`，与 `com10/configs/hisi810_pack/manifest.xml` 配套 |
| Kirin-Tool 的 `loaders/hisi810/*.ktl` | Kirin-Tool 发布包 |
| `sec_usb_xloader.img`、`sec_usb_xloader2.img`、`sec_fastboot.img` | HUA Tools 的 `BOOT_UNLOCK/HISI/KIRIN 810` 目录，与 `com10/configs/kirin810_unlock/KIRIN 810.xml` 配套 |

## 使用步骤

1. 安装 `driver/usbcom10_ext` 中的驱动（或运行驱动安装包），确认设备管理器中能够识别 `HUAWEI USB COM 1.0`。
2. 按正确顺序连接测试点、工程线、手机和电脑，使设备进入 COM1.0。连接顺序和照片见 `images/` 以及 [notes/03-com10-rescue.md](../notes/03-com10-rescue.md)。
3. 用 `com10/hisi-idt` 或 Kirin-Tool 的 VCOM Operations 加载 xloader、uce 和 fastboot。加载成功后屏幕显示 `PHONE Unlocked`，换用普通数据线后 `fastboot devices` 可以看到设备。
4. 在 board fastboot 中可以查询设备信息、备份分区，或刷写不受保护的分区。此时 `FB LockState` 为 `UNLOCKED`，`USER LockState` 仍为 `LOCKED`。

## 限制

- board fastboot 中的 `oem unlock` 和 `flashing unlock` 返回 `invalid command`；`oem hwdog certify enc begin` 返回一个 token，但没有华为私钥就无法生成有效的 `slock`。
- `fastboot`、`vbmeta` 等受保护分区只接受官方固件包中与设备匹配的镜像。恢复这些分区时应从官方 `UPDATE.APP` 中提取镜像，不能用 `dd` 备份的内容。
- 不要把系统降到 102.0.0.291 以下。`vrl` 会拒绝启动，而且熔断的设备在旧固件上会失去正常的 USB 功能。
