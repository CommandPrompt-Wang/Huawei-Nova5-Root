# kernel/ — 内核源码与 SukiSU 4.14 patch

- `SEA_AL00_02_HM_opensource-kernel-4.14.116.tar.gz` — 华为 `SEA_AL00_02_HM_opensource/kernel`（4.14.116，解压约 988.5MB / 73,929 files）打包，196.4MB。**不随仓库**，与降级包一起存档在百度网盘 Huawei-ROM（链接见 [notes/04-bootloader-unlock.md](../../notes/04-bootloader-unlock.md) 的"降级包存档"一节）；SHA256 `4bbc5b6f7a2323f9ab71be99aed19b91587ba9e1151d3a093a0a3945b6b25401`。本地构建时取回放到本目录，`.gitignore` 已排除该文件。
- `sukisu.tar.gz` — SukiSU-Nova 源码 tar（7.59MB）。
- `patch-4.14/` — 4.14 适配 patch/兼容层：
  - 基础适配：`ksu_compat414.h`、`ksu_minmax.h`、`shims414.c`、`rules_stub414.c`、`sepolicy_stub414.c`、`selinux_hide_stub414.c`、`seccomp_cache_414.c`、`ksu_abi414_syscall.py`。
  - SELinux 策略编辑扩展（研究阶段的路线 1，见 [../../notes/08-selinux-policy-edit.md](../../notes/08-selinux-policy-edit.md)）：`sepolicy_cow414.c`（COW 策略编辑器，替换 `sepolicy_stub414.c`）、`rules414.c`（规则集，替换 `rules_stub414.c`）、`shims414.c.fixed`（CFI 修复版，构建时替换 `shims414.c`）。
  - setenforce 控制扩展（研究阶段的路线 3，控制策略编辑后的 permissive 状态）：`enforce_hijack.c/h`（挂钩 read/write，写入 0/1 时调用 `ksu_control_permissive()`）、`setenforce_apply.py`（把文件复制到 `feature/` 并接入 `Kbuild` 与 `core/init.c`）。
  - `file_wrapper_414.patch` — 修正 SukiSU 文件描述符 wrapper 在 Huawei 4.14 上的 `alloc_file_pseudo()` 参数（`OPEN_FMODE(flags)`），修复交互式 `su` 读取标准输入返回 `EBADF` 的问题。
- `README_Kernel.txt` / `README_MODULE.txt` / `README_Version.txt` — 华为源码包自带说明。

构建要点（见 `../../notes/06-kernelsu-late-load.md`）：解压内核 tar（先修 CRLF），用设备 `/proc/config.gz` 做 `.config`，`modules_prepare` 通过后按 `patch-4.14/` 适配层编 `kernelsu.ko`；用 `../ksu/modsign/` 的证书和私钥签名后，按所选变体命名为 `kernelsu_signed_selinux.ko`（完整模块，默认）、`kernelsu_signed_selinux_policy.ko`（策略编辑模块）或 `kernelsu_signed.ko`（基础模块）。
