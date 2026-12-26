# 路线 3 接口夺取（临时实验，已搁置）

目的：在 4.14 内核模块中接管 `/sys/fs/selinux/enforce` 接口，让 `setenforce`/`getenforce` 在
`CONFIG_SECURITY_SELINUX_DEVELOP` 未开启的内核上也能工作（模拟 permissive 状态）。

## 事实

- 这台 4.14 内核没有 `setenforce`/`getenforce` 系统调用（arm64 149/183 是 `setresgid`/`mq_timedreceive`）。
- 真正的接口是 selinuxfs 的 `enforce` 文件：`setenforce 0` 写 `/sys/fs/selinux/enforce`，`getenforce` 读它。
- 内核里 `selinux_enforcing` 是常量 1，`sel_write_enforce` 为 NULL，所以写 `enforce` 必然失败。

## 实现

- `feature/enforce_hijack.c`：在 `sys_call_table` 挂钩 `__NR_read` 和 `__NR_write`；通过
  `file->f_op == sel_enforce_ops`（解析符号 `sel_enforce_ops`，失败时按 selinuxfs 的 `enforce` dentry 判断）
  识别目标 fd。
- 模块内保存 `ksu_sim_enforce`（默认 1 = Enforcing，不影响正常观测）。
- 写 `0`/`1` 只改模块内的模拟位；读返回该位。真实 SELinux 判定不变。
- 接入点：`core/init.c` 末尾调用 `ksu_enforce_hijack_init()`，`kernelsu_exit()` 开头调用
  `ksu_enforce_hijack_exit()`；`Kbuild` 加入 `feature/enforce_hijack.o`。
- 构建：`make ARCH=arm64 CC=clang CROSS_COMPILE=aarch64-linux-gnu- LD=ld.lld CLANG_PREBUILTS_PATH=/usr/lib/llvm-18/ M=<k414-mod>/ksu modules`（构建环境见 [root/kernel/README.md](../../root/kernel/README.md)）
- 签名：`openssl cms -sign -binary -noattr -in kernelsu.ko -signer cert.pem -inkey key.pem -outform DER -out sig.der`，
  再追加 `sig.der || 00 00 02 00 00 00 00 00 || sig_len(be32) || "~Module signature appended~\n"`。
  产物：`kernelsu_signed_route3.ko`（5,434,362 字节）。

## 验证（2026-12-26，设备 SEA-AL00）

- 模块加载日志：`ksu: enforce interface hook installed (ops=ffffff8289a68128, sim=1)`
- 修改前：`getenforce` → `Enforcing`，`setenforce 0` → 失败。
- 修改后：
  - `setenforce 0` → `rc=0`，`getenforce` → `Permissive`，`cat /sys/fs/selinux/enforce` → `0`
  - `setenforce 1` → `rc=0`，`getenforce` → `Enforcing`
  - dmesg：`ksu: simulated selinux enforce=0` / `=1`
- 证明只是接口模拟：模拟 permissive 时 `setprop ctl.start mygote` 仍失败（`rc=1`），dmesg 仍有
  `avc: denied ... permissive=0`，真实 SELinux 判定没有改变。

## 状态

- 验证完成后已从 WSL 构建树回滚（`Kbuild`/`core/init.c` 从 `.bak-route3` 恢复，删除
  `feature/enforce_hijack.*`），`kernelsu.ko` 恢复为 5,359,616 字节。
- 设备当前仍运行带该钩子的模块（模拟位为 1），下次重启注入普通模块即可完全移除。
- 本目录保留源码和 `patch.py`，需要时可重新应用。
