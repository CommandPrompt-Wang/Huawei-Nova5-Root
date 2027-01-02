# Huawei Nova 5 (SEA-AL00) Root

本仓库整理华为 nova 5 `SEA-AL00`（Kirin 810）的临时 root 方案、COM1.0 救砖工具和研究笔记：零售机为 HarmonyOS 2.0.291（内核 4.14.116），另有一台 EMUI 9.1.1.110 工程机（内核 4.9.154，见 [notes/10-future-work-2027.md](notes/10-future-work-2027.md)）。

研究的结论是：设备可以通过 CVE-2023-6241 获得临时 root，并以 late-load 方式运行 SukiSU-Nova（KernelSU）。直接解锁 bootloader 的路径（`oem unlock`、华为私钥签名、写入分区）全部不可行。2026-12-31 实测了最后一条组合路径——临时解锁 fastboot 后直刷 EMUI 9.1——刷完后设备黑屏、无 eRecovery/fastboot；随后用 COM1.0 加载 board fastboot 回刷完整 2.0.291 恢复。**降级法基本被否决**，详见 [notes/04-bootloader-unlock.md](notes/04-bootloader-unlock.md)。

## 目录

| 路径 | 内容 |
|---|---|
| `get-root.ps1` | 一键临时 root 脚本：推送文件、循环执行 exploit、实时显示完整日志并验证 root |
| `root/` | exploit、签名后的内核模块与签名材料、ksud、管理器、运行日志，以及内核 4.14 的适配代码 |
| `savior/` | COM1.0 救砖工具：Kirin-Tool 与 hisi-idt 的源码和可执行文件、bootloader 配置、驱动、测试点和工程线照片 |
| `notes/` | 按主题整理的研究笔记，以及 `appendix/` 下的原始记录 |
| `archived/` | 文章类参考资料的离线存档：HTML 正文、Markdown（含本地图片） |

各目录的详细说明见 [root/README.md](root/README.md)、[savior/README.md](savior/README.md)、[notes/README.md](notes/README.md) 和 [archived/README.md](archived/README.md)。

## 当前状态

- **临时 root 可用。** `cl_root` 利用 CVE-2023-6241 建立任意物理读写，把签名后的 `kernelsu_signed.ko` 以 `allow_shell=1` 参数装入运行中的内核。`adb shell 'su -c id'` 返回 `uid=0(root)`，进程拥有全部 capability，但 SELinux 仍处于 Enforcing 状态，域为 `u:r:shell:s0`。模块在重启后消失，需要重新运行 `get-root.ps1`。不依赖 PC/adb 的 app 版本见 [JITBreak](https://github.com/CommandPrompt-Wang/JITBreak)。
- **管理器需要使用 JITBreak 特供版。** SukiSU-Nova 官方管理器 v3.0.0（35000-6）自带的 `ksud` 是 uapi 6，与本内核（35204-7）不匹配，官方版不能用于本内核；请使用 JITBreak 特供版管理器（fork <https://github.com/CommandPrompt-Wang/SukiSU-Nova> 的 `jitbreak` 分支，release <https://github.com/CommandPrompt-Wang/SukiSU-Nova/releases/tag/jitbreak-35199>，仓库中已备份为 `root/manager/SukiSU_Nova_v3.0.0_35199-release.apk`），安装与注册步骤见 [root/README.md](root/README.md) 和 [JITBreak README](https://github.com/CommandPrompt-Wang/JITBreak#管理器)。
- **Xposed 框架需要完整 ko。** 基础模块的 `su` 停留在 `u:r:shell:s0` 域，模块启用流程所需的 `ctl.start`、`ctl.stop` 被 SELinux 拒绝。改用完整模块 `kernelsu_signed_selinux.ko`（合并了路线 1 与路线 3）后，`su` 域为 `u:r:ksu:s0`，`ctl.start/ctl.stop` 可用，软重启可完成，Zygisk Next 注入正常，`setenforce 0/1` 也能真正切换整份策略的 permissive 状态；交互式 `su` 可正常使用。LSPosed 因无法兼容 HarmonyOS 的 Maple runtime 而不可用。我们更换并适配了 [Vector 实现](https://github.com/CommandPrompt-Wang/Vector)，但是 system_server 目前仍然没有实现注入。**因此 Xposed 实现也是特供的**；详见 [notes/09-vector-adaptation.md](notes/09-vector-adaptation.md)。
- **bootloader 保持锁定。** 设备的 eFuse 已熔断；`oem unlock` 已从固件中移除；USER Lock 在系统侧固定为锁定；FB Lock 的解除依赖华为私钥签名的 `slock`。`vrl` 把可启动的最低版本限制在 102.0.0.291，dload、HiSuite Proxy 和 HiSuite 官方回滚三种降级方式都被拒绝；2026-12-31 改用 COM1.0 临时 FB 解锁 + Full OTA 直刷 EMUI 9.1（ptable + 完整包 + 工程机 VRL 对），刷后黑屏、无 eRecovery/fastboot，随后回刷 2.0.291 恢复——**降级法基本被否决**，根因未定位，见 [notes/04-bootloader-unlock.md](notes/04-bootloader-unlock.md)。研究中用到的 HarmonyOS 2.0.291 与 EMUI 9.1 降级包已存档到百度网盘（链接见同一文档）。
- **COM1.0 加载链可用，但前提是物理连接可靠。** 在测试点短接和三代工程线的配合下，可以把 xloader、uce 和 fastboot 加载到 RAM，用于测试 OEM 命令或在分区损坏/降级失败后恢复设备；2026-12-31 曾用它 + 完整 2.0.291 包恢复 9.1 失败状态。电池松动时上传全部 ACK 也不会有 fastboot，详见 [notes/03-com10-rescue.md](notes/03-com10-rescue.md)。
- **已收得一台 EMUI 9.1.1.110 工程机（log 构建），2027-01-02 完成一轮验证。** 该机为工程固件（FB 解锁、`oemmode=rd`、eng overlay）。CVE-2023-6241 在其 4.9.154 内核上同样成立：**JITBreak 已适配并在设备上验证走通**（任意物理读写 → cred → SELinux bypass → root），是该机当前可用的 root 方案。**KernelSU 在 9.1 上不可行**：内核镜像的导出符号表（`__ksymtab`/`__kcrctab`）整段为 0 且 `.rodata` 受 HKIP 保护，LKM 无法加载；内置内核（RKSU/SukiSU）被启动校验拦住——bootloader 校验镜像自带的华为签名（未签名内核 `dd` 后无法启动，`fastboot flash` 只认更新包里的签名 KERNEL）。已验证 kernel 分区的备份与恢复流程（185→110 dd）。其它：9.1 无动态分区（进 fastboot 用 `adb reboot bootloader`）；fastboot 只读命令面已黑盒探明；RAM 扫描无 fastboot 明文；锁状态来自 HMAC 保护的 oeminfo，ROM 侧无杠杆。详见 [notes/10-future-work-2027.md](notes/10-future-work-2027.md)（原始数据见 `notes/appendix/` 下 2027-01-02 的附录）。

## 截图

<table>
  <tr>
    <td colspan="2" align="center"><a href="images/screenshot-shell.png"><img src="images/screenshot-shell.png" width="600" alt="adb shell root"></a><br><sub>adb shell 'su -c id'</sub></td>
  </tr>
  <tr>
    <td align="center" valign="top"><a href="images/screenshot-sukisu.png"><img src="images/screenshot-sukisu.png" width="260" alt="SukiSU Nova"></a><br><sub>SukiSU-Nova 管理器</sub></td>
    <td align="center" valign="top"><a href="images/vector-manager-home.png"><img src="images/vector-manager-home.png" width="260" alt="Vector manager"></a><br><sub>Vector 管理器："异常"指无法注入 system_server，为预期现象</sub></td>
  </tr>
</table>


## 注意

- 模块加载后不建议运行 `xqsu`，也不要结束 `xqroot` 进程，否则设备会因内核 panic 重启，原因见 [notes/06-kernelsu-late-load.md](notes/06-kernelsu-late-load.md)。
- 不要用 root 向 `fastboot`、`vbmeta` 等受保护分区写入非官方镜像，这会导致设备无法启动。
- `root/ksu/modsign/key.pem` 是模块签名私钥，设备序列号等状态信息也不应公开。
