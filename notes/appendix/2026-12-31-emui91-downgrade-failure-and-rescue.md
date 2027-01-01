# EMUI 9.1 直刷失败与 2.0.291 恢复记录（2026-12-31）

> 整理后的结论见 `../01-overview.md`、`../03-com10-rescue.md`、`../04-bootloader-unlock.md`、`../07-lessons-and-references.md`。本文记录 2026-12-31 的实际过程；文中路径均相对当时的工作区（未随仓库保存）。

设备：HUAWEI nova 5 `SEA-AL00`，Kirin 810（`orlando`），serial `<device-serial>`，eFuse 已熔断。当天开始前状态：HarmonyOS 2.0.0.291（`C00E230R1P3`），临时 root 可用。

## 0. 结论速览

- 用 COM1.0 加载的 board fastboot（临时 FB 解锁）**直刷 EMUI 9.1（ptable、Base/Cust/Preload、工程机 9.1 VRL 对）后设备黑屏**：没有显示，无 eRecovery，无 fastboot 枚举，音量键 + 电源无反应。**降级法在本机实测失败，基本被否决。**
- 失败根因**没有定位**。VRL/防降级、旧 bootloader 与熔断机的兼容性、分区布局等都只是候选；不能把失败归因于此前推测的 "VREGBYPASS 导致 USB 失效"——9.1 没有启动到可观察 USB 的阶段。
- 恢复成功：电池接牢 + COM1.0 → RAM board fastboot → 换普通线 → `fullota_flash.py --flash` 刷完整 2.0.291（49 条 / 6,493,276,104 B，全部 rc=0）+ 原厂 `vrl` / `vrl_backup` → eRecovery 清理 → 正常启动。验证：`SEA-AL00 2.0.0.291(C00E230R6P3)`、Android 10、`verifiedbootstate=green`、`flash.locked=1`、`sys.boot_completed=1`。
- 关键教训：电池松动期间，串口层每次 `ALL_UPLOADED` 都成功但始终没有 fastboot；电池接牢并重新进入 COM1.0 后一次成功。**传输 ACK / `ALL_UPLOADED` 不能证明 board fastboot 已运行或 fastboot 可用。**
- 恢复后锁回到 LOCKED，root 失效；已用 JITBreak 重新提权，并补装 ksud、allowlist、SukiSU 管理器与动态管理器注册。

## 1. 背景与准备

- 当天先用同一套工具做了 2.0.291 同版本全量预演（Phase 1）：`boot`/`vbmeta`、完整 2.0.291 包 49 条全部 OKAY，eRecovery 清理后正常启动（`C00E230R6P3`）。这证明恢复通道可用。
- 9.1 包在 `999_OTA\dload_911\`（`update_sd_base.zip` + `SEA-AL00_all_cn\update_sd_cust_SEA-AL00_all_cn.zip` + `update_sd_preload_SEA-AL00_all_cn_R6.zip`）；9.1 ptable 73 分区、无 `super`、含 XLOADER（208,896）与 FASTBOOT（3,209,600）；**不含 `vrl` / `vrl_backup`**。
- 9.1 VRL 取自 9.1.1.110 工程机：`91eng\eng91_vrl.bin` 与 `eng91_vrl_backup.bin`，各 524,288 B，SHA256 `9921ab20b91b818ef456af8873981476f1f5f34323ff8bf46ca1fa476da83de0`（两者相同）。
- 原厂 2.0.291 VRL 对在 `1_Bootloader\backups\20261231_retail_2.0.291\partitions\vrl.bin` 与 `vrl_backup.bin`，各 524,288 B，SHA256 均为 `ada61b7bf2e608bcdc2771f411955a0355f934fbd6beaa652a4811ea0bbcf1ff`。

## 2. Phase 2：刷入 EMUI 9.1

- `fastboot flash ptable`（9.1，200,704 B，SHA256 `33f733a6cbcf1c1eaced12e769f6b44468993833abb91c04841704985da9e648`）+ 9.1 Base/Cust/Preload：**44 个写入条目 / 5,581,990,212 B，全部 rc=0**（`logs\P2_flash_20261231_181140.log`、dry-run `logs\P2_20261231_dryrun.log`）。
- 随后写工程机 9.1 `vrl` 与 `vrl_backup`：两者均返回 Writing OKAY。
- 之后**没有观察到任何成功的 9.1 启动或 eRecovery**：屏幕全黑，音量上/下 + 电源无反应。最终写入与观察到黑屏之间没有可见的 `fastboot reboot` 调用记录。
- 此时 flash 内容：9.1 ptable + 9.1 suite + 工程机 9.1 VRL 对。

## 3. 失败的加载尝试（含干扰因素）

- 18:11–19:1x 多次运行 `kirin810_full4.py`（COM1.0 加载链：null → 重插 → xloader → pwn → uce → fastboot）：每次传输均全部完成（`ALL_UPLOADED`），但始终没有 `fastboot devices`（`18D1:D00D`）。换过普通线，同样没有。
- ~18:33 发现电池连接松动并重接；随后确认电池状态良好。此前多次"无 fastboot"的测试都发生在电池松动期间。
- `load_diag.py`：上传全部完成后，串口先读到 3 个字节（脚本把非打印字节渲染为 `...`，真实字节不确定），随后 `GetOverlappedResult` 报 `PermissionError`（端口消失）；之后 COM7 又出现。**不能据此断定是复位、关机还是哪一阶段失败。**
- 尝试 HUT（Huawei-Unlock-Tool V33F，`gh` 下载，源码克隆在 `1_Bootloader\hut\src`）：
  - HUT 的 Kirin810 工厂包（`hisi810_pack`，与 HUT 下载的 `hisi810.zip` 同为 `UnlockedHuaweiBootloader` 的 hisi810 包；manifest 中 SHA1 与本地文件一致）按 `Window.cs` `ConnectKirin()` → `HISI.FlashBootloader()` → `ImageFlasher` 的流程，用 IDT 的 `head/data/tail` 帧依次上传 `xloader@0x22000`（163,840 B）、`uce@0x60000000`（53,248 B）、`fastboot@0x1C000000`（5,197,824 B）。
  - **没有 head-resend pwn，也不做 null/物理重插**；上传完成后用 LibUsbDotNet 等待 `18D1:D00D`。
  - 实测：三次镜像全部上传完（合计 5,414,912 B），但等不到 fastboot（`TimeoutWait error`、`Device port not found`）；第二次运行在 fastboot 阶段后出现 .NET 异常（日志在 HUT 安装目录的 `LOGS/19-8-55=LOG.txt`）。
  - 注意：若 HUT 连上 fastboot，它会调用 `HISI.ReadInfo()` 再 `HISI.UnlockFBLOCK()`（写 nvme `FBLOCK=1`，还可能在失败时改用 `oem hwdog certify`）。这违反本项目"不写 nvme"的约束，因此即便以后使用 HUT，也不能让它走到连接成功之后。
  - HUT 的 hisi810 工厂包并不是 Kirin-Tool board fastboot 的替代品：其流程和本次结果都未能让它进入 fastboot，也不能据此推断"某个 EMUI 版本的匹配加载器"。
- HUT 之后曾直接重跑原加载脚本，停在 xloader 第 8 帧（无 ACK）：设备此时处于 HUT 上传后的中间状态，不是干净的 BootROM。**使用其他加载工具后必须重新断电、重进 COM1.0，才能再用原脚本加载。**
- 失败窗口内还查阅了其他机型的类似报告作为参考：Kirin-Tool issue #2（P40 Pro 在 Software TP 后完全无反应）、论坛帖（Kirin 960 机型改写 xloader 后黑屏仅剩 COM1.0，刷回原厂 xloader 后恢复）、Kirin-Tool Linux 移植版的实测笔记（xloader/uce/fastboot 代际不匹配会导致黑屏或无枚举）等。均非本机型的精确复现，只作为假设输入；后来同一套 Kirin-Tool 加载链在电池接牢后正常工作，"加载器代际不匹配"这一假设对本机的加载失败不成立（它仍是 9.1 本身无法启动的候选原因之一，见 §2）。

## 4. Phase 3：恢复 2.0.291

- 电池接牢、重新进入干净 COM1.0 后，`kirin810_full4.py` 加载成功：null 收到 ACK，xloader 阶段先无 ACK，按脚本提示做物理重插后继续（正常流程），pwn → uce → fastboot 完成（`ALL_UPLOADED`）；**换普通 USB 线后 `fastboot devices` 立即出现设备**。board fastboot 状态：`FB LockState: UNLOCKED`、`USER LockState: LOCKED`，`oem ktoolver` → `Kirin-Tool verify OK`。
- `fullota_flash.py --flash`（2.0.291 Base/Cust/Preload，`--keep-temp`）：**49 个写入条目 / 6,493,276,104 B，全部 rc=0，`[done] OK`**（`logs\P3_restore_full_20261231.log`；临时目录 `999_OTA\temp_fullota\run_20261231_193022`）。
- 写回原厂 VRL 对（见 §1）：`fastboot flash vrl`、`fastboot flash vrl_backup` 均 Writing OKAY（`logs\P3_vrl_reboot_20261231.log`）。
- **刷写全程手机屏幕黑屏，这不符合 board fastboot 的正常表现**：正常加载成功后屏幕应显示猫图与 `PHONE Unlocked` 及仓库链接（见 `../03-com10-rescue.md`）。本次屏幕未点亮，但电脑端持续有 USB 插入提示音、`fastboot devices` 可见、刷写逐项 OKAY，说明加载器在正常运行。黑屏发生在 9.1 重分区之后，原因未查明（未验证是否与显示参数读取有关）。
- `fastboot reboot` 后进入 eRecovery，按之前成功时的做法清理；期间卡第一屏或卡 recovery 时强制重启重试（不要求一次清理走完）。随后正常启动。
- ADB 验证：

```
ro.build.display.id      SEA-AL00 2.0.0.291(C00E230R6P3)
ro.build.version.release 10
ro.build.version.emui    EmotionUI_12.0.0
ro.boot.verifiedbootstate green
ro.boot.flash.locked     1
sys.boot_completed       1
device_provisioned       1
user_setup_complete      1
```

- 恢复后 `/data/adb` 不存在、adb shell 为 `uid=2000(shell)`：锁回到 LOCKED，root 丢失（与预期一致）。

## 5. 恢复后的 root 与动态管理器

- 仓库根目录的 `get-root.ps1 -Serial <device-serial>` **一次成功**：`kernelsu 606208 0 - Live`，`allow_shell=Y`；in-process su daemon socket 在 `/data/local/tmp/temp_su.sock`（`logs\P3_root_20261231.log`）。
- 恢复出厂后 `/data/adb/ksud` 不存在，`su` 初始不可用。用 `xqsu -c` 补装：
  - `/data/adb/ksud`（6,455,824 B，`chmod 700`，root:shell）
  - `/data/adb/ksu/.allowlist`（792 B，`chmod 600`，root:shell）
  - `su -c id` → `uid=0(root) gid=0(root) groups=0(root) context=u:r:ksu:s0`。
- 管理器 `SukiSU_Nova_v3.0.0_35199-release.apk`（仓库 `root/manager/` 有备份，SHA256 `a0dbc293b0ddfd58dbd045ea4942d8f2f977d1bf14b44e12cb37aa5ef535c82f`）：首次安装被系统拦下（`INSTALL_FAILED_ABORTED: User rejected permissions`），在设备端关闭安装确认提示后 `adb install -r` 成功；包名 `com.sukisu.nova`，`v3.0.0` / versionCode 35199。
- **动态管理器**：`ksud manager list` 初始为 `enabled: false`，SukiSU 管理器内显示"未安装"。从 APK 的 v2 签名块解得签名证书（DER 835 B，SHA256 `9c537bc759003ca6fdeabcd507caf09ec4bd0c5bdbc9faa36eb747215aa21847`）后执行：

```
su -c "/data/adb/ksud manager add com.sukisu.nova 835 9c537bc759003ca6fdeabcd507caf09ec4bd0c5bdbc9faa36eb747215aa21847"
su -c "/data/adb/ksud manager set-enabled true"
```

  `ksud manager list` 变为 `enabled: true` 并列出 `com.sukisu.nova`（uid 10199）。该注册只在内核内存中，重启 + 重新提权后需重新执行；JITBreak 应用 v0.1.4（`moe.lovefirefly.jitbreak`，release 构建的 `app-release.apk`，SHA256 `d9955e18…625b`）会在提权成功后自动注册，已安装并启动验证。

## 6. 结论

1. **EMUI 9.1 直刷路径在本机实测失败**：临时 FB 解锁 + Full OTA 直刷 9.1 ptable/完整包/工程机 9.1 VRL 对后设备黑屏、无 eRecovery、无 fastboot。根因未定位，未证实的 VREGBYPASS 假设不能当作结论。
2. **恢复路径已验证**：COM1.0 BootROM → RAM board fastboot（Kirin-Tool hisi810 套件）→ 普通线 → 完整 2.0.291 包 → 原厂 VRL 对 → eRecovery 清理 → 启动；恢复后 `green`、`flash.locked=1`。
3. **ACK / 上传完成不是 board fastboot 已运行的证据**；电池接牢、短接可靠、物理重插和换普通线都是必要条件。此前认为 COM1.0 通道总能独立恢复，这一说法不成立。
4. 恢复后锁为 LOCKED、root 丢失；root 需用 JITBreak 重新提权（临时，重启失效）。管理器使用 JITBreak 特供版，且每次提权后要注册动态管理器。
5. 原计划的 Phase 4（9.1 后 nvme 解锁实验）不再进行。

## 7. 当时工作区的文件与日志索引

| 文件 | 内容 |
|---|---|
| `logs\P2_flash_20261231_181140.log` | Phase 2 完整刷写（44 条） |
| `logs\P2_20261231_dryrun.log` | Phase 2 dry-run |
| `logs\P3_restore_full_20261231.log` | Phase 3 完整回刷 2.0.291（49 条） |
| `logs\P3_vrl_reboot_20261231.log` | 原厂 VRL 对写入 + reboot |
| `logs\P3_root_20261231.log` | 恢复后重新提权 |
| `999_OTA\fullota_flash.py` | Full OTA 刷写工具（dry-run 默认，`--flash` 才真刷） |
| `1_Bootloader\kirin810_full4.py` | COM1.0 加载链（null → 重插 → xloader → pwn → uce → fastboot） |
| `1_Bootloader\hut\` | HUT V33F 解包与源码（参考） |
| `999_OTA\temp_fullota\run_20261231_193022` | Phase 3 解包/合并目录（`super_merged.img` 4,928,041,176 B）；**2027-01-01 已清理**（17.7 GB 临时产物，可由 `fullota_flash.py` 从 Dload 包重新解出） |
| `PLAN-911-DOWNGRADE.md`、`SEA-AL00-HANDOFF-2026-12-31.md` | 工作区的计划与交接文档（同步更新） |
