# SELinux 策略编辑与 su 域（路线 1 + 路线 3）

[06-kernelsu-late-load.md](06-kernelsu-late-load.md) 的"能力边界"一节列出了三条改进路线：sepolicy 编辑（路线 1）、内核侧 AVC 绕过（路线 2）、sucompat 拦截 `setenforce`（路线 3）。本文记录已经实施并验证的两条：路线 3（接口夺取，已完成并搁置）和路线 1（COW 策略编辑，已验证）。原始实验记录见 [appendix/2026-12-26-to-27-route1-selinux-work-log.md](appendix/2026-12-26-to-27-route1-selinux-work-log.md)。

## 背景：本机 SELinux 策略内存的特殊性

HarmonyOS 2.0.291 的 4.14 内核把 SELinux 策略数据放进 HKIP 的 prmem 池（`struct prmem_pool selinux_pool`，类型 `ro_recl`），运行时被 `set_memory_ro` 保护：

- 直接改写现有策略结构（例如 `p_types.table->htable` 的桶链）会触发内核 Oops（write to read-only），设备重启；
- `set_memory_rw()` 对 prmem 页返回 `-EINVAL`；`__change_prmem_common()` 返回 0 但页权限实际未变；
- prmem 运行时 free pages 为 0，内核自带的 `ebitmap_set_bit()`（`pzalloc`）/`pzalloc` 分配路径都会失败，因此 SukiSU 上游基于"复制整个策略再加载"的 sepolicy 编辑在本机不可用。

策略重载（`security_load_policy`）同样被 prmem 拒绝：用 magiskpolicy 生成的完整策略（1,332,076 字节）加载返回 `-ENOMEM`，失败路径还会泄漏已分配的 prmem 页。所以唯一可行的是**不重载策略、在现有 policydb 上做写时复制（COW）编辑**。

## 路线 3：sucompat 拦截 setenforce/getenforce（已完成，已搁置）

思路：`selinux_enforcing` 在本机是编译期常量（未开启 `CONFIG_SECURITY_SELINUX_DEVELOP`），`setenforce` 在内核侧必然失败；但 sucompat 已经接管了 `sys_call_table` 的若干表项，于是再挂钩 `read`/`write`，识别对 `/sys/fs/selinux/enforce` 的访问，用模块内维护的模拟位处理 `setenforce 0/1` 和 `getenforce`。

验证结果：

- `setenforce 0` 返回 0，`getenforce` 输出 `Permissive`；`setenforce 1` 后恢复 `Enforcing`；
- 真实 SELinux 仍然拒绝 `setprop ctl.start`——模拟位只欺骗了流经 sucompat 的读写，AVC 检查没有变化。

该路线只改变"看起来 permissive"，不改变访问判定，收益有限；完成后按计划搁置，**未接入现有模块**。源码和记录保存在研究机本地（`route3/`：`enforce_hijack.c/h`、`patch.py`、`kernelsu_signed_route3.ko`、README）。

## 路线 1：COW 策略编辑（已验证）

实现位于 `root/kernel/patch-4.14/`：

| 文件 | 内容 |
|---|---|
| `sepolicy_cow414.c` | COW 策略编辑器，实现 SukiSU `selinux/sepolicy.h` 的全部 `ksu_*` 接口 |
| `rules414.c` | 规则集与入口 `apply_kernelsu_rules()`（替换原来的 `rules_stub414.c`） |
| `shims414.c.fixed` | `shims414.c` 的 CFI 修复版（见下文），构建时替换原文件 |

对应产物是签名后的模块 `root/ksu/modsign/kernelsu_signed_route1_cowfull4.ko`（5,423,506 字节，SHA256 `3851137026770C975911DBE67B595D36045C6009C617B17C060D98CF62975885`）。

### COW 设计

核心原则：**绝不写现有策略内存**。所有要修改的结构都深拷贝到 kmalloc 内存，再把 policydb 里的指针换掉（policydb 本身可写）：

- `add_type`：复制 `p_types` 哈希表（新哈希表 + 目标桶节点链）并插入新 type；复制并扩展 `type_attr_map`、`type_val_to_struct`、`sym_val_to_name[SYM_TYPES]` 三个数组；深拷贝 `p_roles` 哈希表和全部 `role_datum`（含 `types` ebitmap 节点）为新 type 置位；
- `add_typeattribute`：只改新 type 在 `type_attr_map` 里的 ebitmap（整链复制后置位），跳过 constraint ebitmap（那是只读的 `constraint_expr`）；
- `add_rule`：先复制 `te_avtab.htable` 指针数组，插入时把目标桶的节点链深拷贝到 kmalloc 再挂新节点；
- permissive 置位：`permissive_map` 的 ebitmap 节点同样 kmalloc，不调用内核 `ebitmap_set_bit()`。

### 开发中踩过的三个坑（都已修复）

1. **avtab 哈希少了 finalization。** `km_avtab_hash` 最初只抄了内核 `avtab_hash()` 的 `mix()` 部分，漏了末尾的 `hash ^= hash>>16; hash *= 0x85ebca6b; ...`。规则被插进错误的桶，内核查不到——表现为 `permissive_map` 生效但所有 allow 规则的 allowed 位都是 0。
2. **就地修改只读 avtab 节点导致崩溃。** 哈希修好后，`km_get_avtab_node` 在 base policy 里找到同 key 节点时直接改 `node->datum`，而该节点在只读 prmem 里，模块一加载设备就重启。修复为总是分配新的 kmalloc 节点、复制原 datum 再插入（allowed/auditallow 由内核 OR、auditdeny 由内核 AND，语义不变）。
3. **shim 的 CFI 违规导致 HISEC 重启。** `shims414.c` 的 `__arm64_sys_close/__arm64_sys_setns/__arm64_sys_unshare` 通过函数指针调用 `sys_close` 等，与内核 CFI 类型哈希不匹配，触发 `CFI failure (target: SyS_close)` 并被 blackbox 重启；`__flush_dcache_area` 的间接调用同理。修复：这几个函数和 `ksu_syscall_call` 加 `__nocfi`，`__flush_dcache_area` 改为内联 `dc civac` 指令。修复版保存为 `shims414.c.fixed`。

### 规则集（rules414.c）

在 `policy_rwlock` 写锁保护下应用到 live policydb，然后 `avc_ss_reset(0)` + `selnl_notify_policyload` 等刷新 AVC 缓存：

- 新类型：`unshare_lock_file`（Zygisk Next）、`lsposed_file`（LSPosed）、`ksu`（domain）、`ksu_file`；
- permissive：`shell`、`system_server`、`zygote`、`installd`、`ksu`；
- Zygisk Next sepolicy.rule：`system_server→system_server process execmem`、`zygote→zygote process execmem / capability sys_chroot`、zygote 对 `unshare_lock_file`/`unlabeled`/`nsfs` 的 file 规则（`nsfs` 类型在本机策略中不存在，两条被跳过）；
- LSPosed sepolicy.rule：`domain→lsposed_file dir/file`、`system_server→apk_data_file file execute`、`installd→dex2oat process2 nosuid_transition`；
- KernelSU 基础规则：`domain→ksu_file`、`domain→ksu binder`、`init→ksu`。

### 验证结果

模块加载后（`ksu_dbg_work.log`：`unshare_lock_file=2776、lsposed_file=2777、ksu=2778、ksu_file=2779`，`rules applied`，`avc_ss_reset ok`）：

| 验证项 | 结果 |
|---|---|
| `su` 进程域 | `u:r:ksu:s0`（此前为 `u:r:shell:s0`） |
| `getenforce` | 仍为 `Enforcing`（真实 enforcing 未关） |
| `setprop ctl.start mygote` / `ctl.stop logd` | rc=0（此前被 SELinux 拒绝） |
| `ksud soft-reboot` | 成功，sys.boot_completed 0→1 |
| `/sys/fs/selinux/access` 抽查 | `shell→lsposed_file file`、`shell→ksu_file file`、`init→ksu process` allowed=0xffffffff；`system_server→system_server process` allowed=0x2257ffd（含 execmem 位） |
| `chcon u:object_r:unshare_lock_file:s0` | 成功，access 接口接受该上下文 |

### 依赖此能力验证的模块启用

- **Zygisk Next 1.5.3-880**：软重启后 `zygote_states:3`，zygote64/system_server 的 maps 里出现 `libzygisk.so`；用最小 Zygisk 探针模块验证了 app 进程的 `preApp/postApp` 和 system_server 的 `preServer/postServer` 回调都触发。
- **LSPosed**：SELinux 层面的障碍（`shouldSkipSystemServer()` 的 execmem 检查、`lsposed_file` 访问）全部消除后，仍失败——system_server 里的框架 dex 得到 `InMemoryDexFile[cookie=null]`（1.9.2 和 2.2.3 相同），2.2.3 还触发 lspd native 崩溃和 system_server 的 DexFile finalize SIGSEGV。对照实验证明本机 Maple ART 的 `InMemoryDexClassLoader` 本身可用（root 的 `app_process` 里多种 buffer 来源都能成功加载），失败只发生在 system_server 的 postServer 加载路径。结论：**LSPosed 在该机型（HarmonyOS 2 / Maple runtime）上不可行**，问题在 LSPosed 侧而非 SELinux/root。

## 构建与签名

模块在 4.14.116 源码树外编译（构建命令见 `root/kernel/README.md`），签名流程与 [06-kernelsu-late-load.md](06-kernelsu-late-load.md) 相同：`openssl cms -sign -binary -noattr` 生成 DER 签名后，拼接 `模块 || 签名 || 12 字节 module_signature || "~Module signature appended~\n"`。

`route1` 模块与基础 `kernelsu_signed.ko` 的差别只有三处：`sepolicy_cow414.c`（新增）、`rules414.c`（替换 stub）、`shims414.c` 的 CFI 修复。

## 注意事项

- COW 编辑只增不删：旧策略结构被 kmalloc 副本替换后，原 prmem 内存不回收（运行中策略不可释放），每次 `add_type`/`add_rule` 都有少量常驻内存开销；对 late-load 的临时模块可接受。
- 模块加载后不要把 `policydb` 指针回滚——被替换的桶链与原链共享部分节点，回滚会造成双重释放。
- `kernelsu_signed_route1_cowfull4.ko` 签名私钥与基础模块相同，不随仓库。
