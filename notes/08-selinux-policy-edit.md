# SELinux 策略编辑与 setenforce 控制（路线 1 与路线 3）

[06-kernelsu-late-load.md](06-kernelsu-late-load.md) 在"当前 root 的能力边界"一节列出了三条改进方向：在模块中实现 SELinux 策略编辑（路线 1）、在内核侧绕过 AVC 检查（路线 2）、在 sucompat 中接管 `setenforce`/`getenforce` 接口（路线 3）。其中路线 1 与路线 3 已经实施并合并进同一个内核模块：路线 1 负责在不重载策略的前提下修改 live policydb，创建 `u:r:ksu:s0` 域并补充所需规则；路线 3 负责接管 `/sys/fs/selinux/enforce` 的读写接口，并根据 `setenforce` 的取值调用路线 1 的接口切换整个策略的 permissive 状态。原始实验记录见 [appendix/2026-12-26-to-27-route1-selinux-work-log.md](appendix/2026-12-26-to-27-route1-selinux-work-log.md)。

## 背景：本机 SELinux 策略内存的特殊性

HarmonyOS 2.0.291 的 4.14 内核把 SELinux 策略数据放在 HKIP 的 prmem 池中（`struct prmem_pool selinux_pool`，类型为 `ro_recl`），这部分页面在运行时由 `set_memory_ro` 设置为只读。由此产生了三个限制：

- 直接改写现有策略结构（例如 `p_types.table->htable` 的桶链）会触发内核 Oops，设备随即重启。
- `set_memory_rw()` 对 prmem 页面返回 `-EINVAL`；`__change_prmem_common()` 虽然返回 0，但页面权限实际并未改变。
- prmem 在运行时的空闲页面数量为 0，内核自带的 `ebitmap_set_bit()` 等依赖 `pzalloc` 的分配路径全部失败。SukiSU 上游基于"复制整个策略再重新加载"的实现方式因此在本机不可用。

策略重载（`security_load_policy`）同样不可行：用 magiskpolicy 生成完整策略（1,332,076 字节）后加载会返回 `-ENOMEM`，失败路径还会泄漏已经分配的 prmem 页面。因此本机唯一可行的做法是**不重载策略，直接在现有 policydb 上做写时复制（copy-on-write，以下简称 COW）编辑**。

## 路线 1：基于 COW 的策略编辑

路线 1 的实现位于 `root/kernel/patch-4.14/`，主要包括三个文件：

| 文件 | 内容 |
|---|---|
| `sepolicy_cow414.c` | COW 策略编辑器，实现 SukiSU `selinux/sepolicy.h` 中声明的大部分 `ksu_*` 接口 |
| `rules414.c` | 规则集、`apply_kernelsu_rules()` 入口，以及供路线 3 调用的 permissive 切换接口 |
| `shims414.c.fixed` | `shims414.c` 的 CFI 修复版本，构建时替换原文件 |

### COW 设计

核心原则是不写入任何现有策略内存：所有需要修改的结构都先深拷贝到 kmalloc 内存，再替换 policydb 中对应的指针（policydb 结构本身可写）。

- `add_type`：复制 `p_types` 哈希表（包括新的哈希表数组和目标桶的节点链）并在其中插入新类型；复制并扩展 `type_attr_map`、`type_val_to_struct`、`sym_val_to_name[SYM_TYPES]` 三个数组；深拷贝 `p_roles` 哈希表和全部 `role_datum`（包括 `types` ebitmap 的节点链），为新类型在 role 的 types 位图中置位。
- `add_typeattribute`：只修改新类型在 `type_attr_map` 中的 ebitmap，做法是整链复制后再置位；跳过 constraint ebitmap，因为那部分结构位于只读的 `constraint_expr` 中。
- `add_rule`：先复制 `te_avtab.htable` 指针数组，插入规则时再把目标桶的节点链深拷贝到 kmalloc 内存，然后挂入新节点。
- permissive 置位：`permissive_map` 的 ebitmap 节点同样通过 kmalloc 复制后修改，不调用内核的 `ebitmap_set_bit()`。

### 开发过程中发现并修复的三个问题

1. **avtab 哈希函数缺少末尾的 finalization。** `km_avtab_hash` 最初只照搬了内核 `avtab_hash()` 的 `mix()` 部分，遗漏了末尾的 `hash ^= hash >> 16; hash *= 0x85ebca6b; hash ^= hash >> 13; hash *= 0xc2b2ae35; hash ^= hash >> 16;`。结果是规则被插入错误的哈希桶，内核在查询时找不到它们。当时的表现为：permissive 位正常生效，但所有 allow 规则的 allowed 位都是 0。
2. **就地修改只读 avtab 节点导致设备重启。** 哈希函数修正之后，`km_get_avtab_node` 在 base policy 中找到具有相同 key 的节点时会直接修改 `node->datum`，而这个节点位于只读的 prmem 中，模块一加载就会让设备重启。修复方式是：每次都分配一个新的 kmalloc 节点，复制原节点的 datum 后再插入。对于 allowed 和 auditallow，内核对重复节点取逻辑或；对于 auditdeny，内核对重复节点取逻辑与，语义保持不变。
3. **shim 函数的 CFI 类型不匹配导致 HISEC 重启。** `shims414.c` 中的 `__arm64_sys_close`、`__arm64_sys_setns`、`__arm64_sys_unshare` 通过函数指针调用 `sys_close` 等内核函数，与内核的 CFI 类型哈希不匹配，触发 `CFI failure (target: SyS_close)` 后被 blackbox 机制重启；`__flush_dcache_area` 的间接调用也存在同样问题。修复方式是给这几个函数以及 `ksu_syscall_call` 加上 `__nocfi`，并将 `__flush_dcache_area` 改为内联 `dc civac` 指令。修复版本保存为 `shims414.c.fixed`。

### 规则集

规则集在 `policy_rwlock` 写锁的保护下应用到 live policydb，随后调用 `avc_ss_reset(0)`、`selnl_notify_policyload` 等接口刷新 AVC 缓存。

- 新增类型：`unshare_lock_file`（Zygisk Next 使用）、`lsposed_file`（LSPosed 使用）、`ksu`（su 域）、`ksu_file`。
- permissive 域：`shell`、`system_server`、`zygote`、`installd`、`ksu`。其中前四个域是在规则修正之前为验证模块启用而设置的，规则修正后是否仍需要保留为 permissive 属于策略取舍问题；当前可发布版本保持这一集合不变，以保证与已验证的行为一致。
- Zygisk Next 的规则：`system_server -> system_server` 的 process `execmem`，`zygote -> zygote` 的 process `execmem` 与 capability `sys_chroot`，以及 zygote 对 `unshare_lock_file`、`unlabeled`、`nsfs` 三类目标的文件访问规则。本机策略中不存在 `nsfs` 类型，因此涉及 `nsfs` 的两条规则被跳过。
- LSPosed 的规则：`domain` 对 `lsposed_file` 的目录与文件访问，`system_server` 对 `apk_data_file` 的 file `execute`，以及 `installd` 对 `dex2oat` 的 process2 `nosuid_transition`。
- KernelSU 基础规则：`domain` 对 `ksu_file` 的访问、`domain` 对 `ksu` 的 binder 访问，以及 `init` 对 `ksu` 的访问。

### 验证结果

模块加载后，`ksu_dbg_work.log` 中依次记录了 `unshare_lock_file=2776`、`lsposed_file=2777`、`ksu=2778`、`ksu_file=2779`、`rules applied` 和 `avc_ss_reset ok`。设备上的验证结果如下：

| 验证项 | 结果 |
|---|---|
| `su` 进程的 SELinux 域 | `u:r:ksu:s0`（此前为 `u:r:shell:s0`） |
| `getenforce` | 仍输出 `Enforcing`，真实的 enforcing 标志没有被修改 |
| `setprop ctl.start mygote`、`setprop ctl.stop logd` | 返回 0（此前被 SELinux 拒绝） |
| `ksud soft-reboot` | 成功完成，`sys.boot_completed` 从 0 变为 1 |
| `/sys/fs/selinux/access` 抽查 | `shell -> lsposed_file` 的 file 访问、`shell -> ksu_file` 的 file 访问、`init -> ksu` 的 process 访问，allowed 均为 `0xffffffff`；`system_server -> system_server` 的 process 访问，allowed 为 `0x2257ffd`，其中包含 `execmem` 位 |
| `chcon u:object_r:unshare_lock_file:s0` | 成功，access 接口接受该上下文 |

## 路线 3：接管 setenforce 接口并控制路线 1

本机内核没有开启 `CONFIG_SECURITY_SELINUX_DEVELOP`，`selinux_enforcing` 是编译期常量 1，`sel_write_enforce` 为 NULL，因此对 `/sys/fs/selinux/enforce` 的写入在内核侧必然失败。路线 3 在 sucompat 的 syscall 挂钩体系上继续挂钩 `read` 和 `write` 两个系统调用，识别针对 `/sys/fs/selinux/enforce` 的文件描述符（优先通过解析得到的 `sel_enforce_ops` 指针判断，如果该符号解析失败，则回退到按 selinuxfs 文件系统名与 dentry 名称判断），并在模块内维护一个模拟的 enforce 状态。

路线 3 此前只修改模块内的模拟位，不改变真实的访问判定。在路线 1 完成之后，两者被合并：`setenforce 0` 不再只是让 `getenforce` 显示 `Permissive`，而是通过路线 1 的 COW 接口把 policydb 中**所有类型**都加入 `permissive_map`，并刷新 AVC 缓存，使 AVC 检查真正按 permissive 处理；`setenforce 1` 则恢复 `setenforce 0` 之前的 permissive 集合。这样，路线 3 的接口就真正控制了路线 1 所编辑的策略状态，而不仅仅是显示层面的模拟。

### 实现

- `root/kernel/patch-4.14/enforce_hijack.c` 与 `enforce_hijack.h`：挂钩 `read` 和 `write`，处理 `setenforce`、`getenforce` 与 `/sys/fs/selinux/enforce` 的读写。写入合法值 0 或 1 后，调用 `ksu_control_permissive(val == 0)`。
- `rules414.c` 中的 `ksu_control_permissive(bool permissive)`：在 `policy_rwlock` 写锁保护下调用 `ksu_apply_permissive_toggle()`，随后刷新 AVC 缓存。
- `sepolicy_cow414.c` 中的 `ksu_apply_permissive_toggle()`：切换到 permissive 时，先对当前 `permissive_map` 做一次快照（把节点链复制到 kmalloc 内存），然后构造一个覆盖全部类型的 `permissive_map`（每 384 个类型一个 ebitmap 节点，节点内所有位都置 1）；恢复时再把快照复制回 `permissive_map`。快照只在第一次 `setenforce 0` 时建立，因此重复执行 `setenforce 0` 不会覆盖它，`setenforce 1` 恢复的是进入 permissive 之前的状态，也就是路线 1 原有的五个 permissive 域。
- 将路线 3 接入模块树的工作由 `root/kernel/patch-4.14/setenforce_apply.py` 完成：它把 `enforce_hijack.c/h` 复制到 `feature/`，在 `Kbuild` 中加入 `feature/enforce_hijack.o`，并在 `core/init.c` 中加入头文件、初始化和退出调用。路线 1 的文件（`sepolicy_cow414.c` 对应 `selinux/sepolicy.c`，`rules414.c` 对应 `selinux/rules.c`）需要事先放好。

### 验证结果

合并后的模块加载后，su 域为 `u:r:ksu:s0`，`getenforce` 输出 `Enforcing`。在设备上依次执行 `setenforce 0`、`setenforce 1`，结果如下：

| 状态 | `getenforce` | `init -> system_file` 的 file 查询（第 6 个字段为 permissive 标志） | `shell -> system_file` 的同项查询 |
|---|---|---|---|
| 初始状态 | `Enforcing` | 0 | 1 |
| `setenforce 0` 之后 | `Permissive` | 1 | 1 |
| `setenforce 1` 之后 | `Enforcing` | 0 | 1 |

其中 `init` 不在路线 1 的 permissive 集合中，因此其 permissive 标志能够直接反映路线 3 对整份策略的切换；`shell` 属于路线 1 原有的 permissive 集合，在切换前后都保持为 1，说明 `setenforce 1` 正确恢复了快照。模块日志中依次出现 `R1 permissive=1`、`R1 avc_ss_reset ok`、`R1 permissive=0`、`R1 avc_ss_reset ok`。同时 `setprop ctl.start mygote` 与 `setprop ctl.stop logd` 仍返回 0。

## 交互式 su 的 fd wrapper 修复

在完整模块的验证过程中发现，不带参数的交互式 `su` 会在打印提示符后立即退出，而 `su -c 'id'` 以及 `su -W`（禁用 fd wrapper）都能正常工作。在 pty 下复现后确认：`su` 的交互式 shell 从标准输入读取时返回 `EBADF`（`read: Bad file descriptor`），因此 shell 读到错误后退出；而 `su -W` 不经过 wrapper，读取正常。

原因是 SukiSU 的文件描述符 wrapper 在 4.14 兼容路径上的参数不匹配。Huawei 的 4.14 内核修改了 `alloc_file_pseudo()` 的第四个参数，它接收的是 `fmode_t` 而不是 `O_*` 标志（同内核的 `drivers/dma-buf/dma-buf.c` 就是按 `OPEN_FMODE(flags)` 传参的）；而 SukiSU 的 `ksu_anon_inode_create_getfile_compat()` 仍然传入 `flags & (O_ACCMODE | O_NONBLOCK)`。结果对于以 `O_RDWR` 打开的终端，wrapper 的 `f_mode` 被算成了 `FMODE_WRITE`（2），并且 `f_flags` 没有被设置。`ksud` 的 `wrap_tty()` 会把 0、1、2 号 fd 替换成这个 wrapper，于是交互式 shell 的标准输入变成只写文件描述符，读取失败并退出；`su -c 'id'` 只需要写输出，因此不受影响。

修复位于 `infra/file_wrapper.c`，补丁文件为 `root/kernel/patch-4.14/file_wrapper_414.patch`：向 `alloc_file_pseudo()` 传入 `OPEN_FMODE(flags)`，并在创建文件后把 `f_flags` 设置为 `flags & (O_ACCMODE | O_NONBLOCK)`，与 `dma-buf.c` 的写法保持一致。修复后，在 pty 下运行交互式 `su` 可以正常进入 root shell、执行命令并退出；`/proc/self/fd/0` 的权限为 `lrwx`，fdinfo 中的 flags 为 `02`（`O_RDWR`），`su -c 'cat'` 也能正确读取标准输入。

## 完整模块与策略编辑模块

完整模块是 `root/ksu/modsign/kernelsu_signed_selinux.ko`（5,515,698 字节，SHA256 `EA3A934547050B8313EB0446DEB08E6322101E6B2844EB7E60DF9320E3A37ECB`），它同时包含路线 1、路线 3、上述 fd wrapper 修复，以及 Vector 适配所需的 SELinux 规则（`xposed_file`、`xposed_data` 两个类型、`appdomain` 对 `default_android_service` 的 `find` 权限，以及 Vector `sepolicy.rule` 的其余规则，见 [09-vector-adaptation.md](09-vector-adaptation.md)）。策略编辑模块是 `root/ksu/modsign/kernelsu_signed_selinux_policy.ko`（5,443,354 字节，SHA256 `0F65D059905C9A34EB45C0F6F5CFF7D17A1E2C6F27004FC0621BB4AEC48158B5`），它包含路线 1、fd wrapper 修复和 Vector 规则，不包含 `enforce_hijack.c/h`，因此 `setenforce` 不会切换整份策略。基础模块 `kernelsu_signed.ko` 仍然保留。

三个模块与基础 `kernelsu_signed.ko` 的差别如下：

- 基础模块：`sepolicy_stub414.c`、`rules_stub414.c` 为占位实现，`su` 域为 `u:r:shell:s0`，模块启用所需的 `ctl.start`、`ctl.stop` 被 SELinux 拒绝。
- 策略编辑模块：增加 `sepolicy_cow414.c` 并替换 `rules414.c`，创建 `u:r:ksu:s0` 域，应用 Zygisk Next、LSPosed 与 Vector 的规则，并包含 `file_wrapper_414.patch` 修复；不包含 `enforce_hijack.c/h`，因此 `setenforce` 不会切换整份策略。
- 完整模块：在策略编辑模块的基础上再增加 `enforce_hijack.c/h`，使 `setenforce` 能够切换整份策略的 permissive 状态。

设备上的管理器已更新为 JITBreak 特供版 `SukiSU_Nova_v3.0.0_35199-release.apk`（versionCode 35199，versionName v3.0.0，SHA256 `A0DBC293B0DDFD58DBD045EA4942D8F2F977D1BF14B44E12CB37AA5EF535C82F`），其内置的 `ksud` 为 uapi 7，与本机内核模块（内核侧 35204，UAPI 7）匹配。

## 依赖此能力验证的模块启用

在路线 1 生效之后，模块启用流程得以继续验证：

- **Zygisk Next 1.5.3-880**：软重启之后 `zygote_states:3`，zygote64 与 system_server 的 maps 中出现 `libzygisk.so`；用最小 Zygisk 探针模块（源码见 [archived/zygprobe](../archived/zygprobe/)）验证了 app 进程的 `preAppSpecialize`、`postAppSpecialize` 回调，以及 system_server 的 `preServerSpecialize`、`postServerSpecialize` 回调都会执行。
- **LSPosed**：SELinux 层面的障碍（`shouldSkipSystemServer()` 所需的 `system_server -> system_server` process `execmem` 权限，以及 `lsposed_file` 的访问权限）在路线 1 修复之后全部消除，但 LSPosed 仍然无法激活。system_server 中的框架 dex 通过 `InMemoryDexClassLoader` 加载时得到 `InMemoryDexFile[cookie=null]`，随后抛出 `ClassNotFoundException`；1.9.2 与 2.2.3 两个版本表现相同，2.2.3 还会触发 lspd 的 native 崩溃以及 system_server 在 `DexFile` finalize 阶段的 SIGSEGV。对照实验表明，本机 Maple 运行时的 `InMemoryDexClassLoader` 本身可用：在以 root 身份运行的 `app_process` 中，无论使用直接 ByteBuffer、只读 mmap、SharedMemory 映射还是 JNI `NewDirectByteBuffer`，都能成功加载同一个 `framework/lspd.dex`。因此失败只发生在 system_server 的 postServer 加载路径，属于 LSPosed 与 Maple 运行时的兼容性问题，与 SELinux 和 root 无关。结论是 LSPosed 在本机型上不可行。
- **Vector**：按 [09-vector-adaptation.md](09-vector-adaptation.md) 修改后，app 进程的 legacy Xposed 模块可以正常加载，`handleLoadPackage` 和 `Activity.onResume` hook 均已在 `system_app` 和 `untrusted_app_27` 进程上验证；system_server 仍然不注入，需要系统框架的模块不可用。模块的 `sepolicy.rule` 不会生效，Vector 的规则已经写入 `rules414.c`。

## 构建与签名

模块在 4.14.116 内核源码树之外编译，构建命令见 [root/kernel/README.md](../root/kernel/README.md)。构建之前需要完成以下准备工作：

1. 用 `sepolicy_cow414.c` 替换模块树的 `selinux/sepolicy.c`，用 `rules414.c` 替换 `selinux/rules.c`；
2. 用 `shims414.c.fixed` 替换 `shims414.c`；
3. 运行 `setenforce_apply.py <模块树>`，把 `enforce_hijack.c/h` 复制到 `feature/` 并接入 `Kbuild` 与 `core/init.c`（完整模块需要这一步；只构建策略编辑模块时跳过）；
4. 应用 `file_wrapper_414.patch` 到模块树的 `infra/file_wrapper.c`（Huawei 4.14 的 `alloc_file_pseudo()` 参数修复）。

签名流程与 [06-kernelsu-late-load.md](06-kernelsu-late-load.md) 相同：使用 `openssl cms -sign -binary -noattr` 生成 DER 签名，然后按 `模块 || 签名 || 12 字节 module_signature || "~Module signature appended~\n"` 的顺序拼接。

## 注意事项

- COW 编辑只增不删：被 kmalloc 副本替换的旧策略结构不会回收（运行中的策略本来也不能释放），因此每次 `add_type`、`add_rule` 以及 permissive 切换都会带来少量常驻内存开销。对于 late-load 的临时模块而言，这一开销可以接受。
- 模块加载之后不要把 policydb 的指针回滚到旧值。被替换的桶链与原链共享部分节点，回滚会造成双重释放。
- 快照机制假定 `setenforce 0` 与 `setenforce 1` 成对使用。如果只执行 `setenforce 0` 而不恢复，模块卸载后策略状态也会随模块一起消失，设备重启后自动回到内核的初始状态。
- 模块签名私钥与基础模块相同，不随仓库保存。
- **不要试图通过 `persist.mygote.*` 关闭 mygote / 替换 Maple**（2026-12-27）。为了让 system_server 从 Maple 切回 ART（以便 Xposed/LSPosed 注入系统框架），曾设置 `persist.mygote.ss.disable=1` 和 `persist.mygote.disable=1` 后软重启，随后设备进入**数据恢复模式**（似乎是一个单独的用户配置文件？）；在数据恢复模式里选择**关机**后陷入 **bootloop**；通过按键进入 **recovery**，经过多次**工厂级重置**并**清理 cache**，系统才恢复。由于修改属性后没有进入过正常系统或者连接上 adb，我们无法确定 system_server 是否真的切到 ART。如果有人想复现并绕过应急系统的覆盖界面，可以尝试修改这两个属性，但是要做好多次重置丢失数据的准备。
