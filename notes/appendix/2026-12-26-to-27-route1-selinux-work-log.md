# 路线 1 试验（进行中）

目标：在 4.14 内核模块里改 SELinux 策略，创建 `u:r:ksu:s0` 域，验证模块启用
（ctl.start/ctl.stop、Zygisk Next、LSPosed）是否可行。

## 结论与证据（2026-12-26 22:57）

### 已完成：permissive_map 注入（kmalloc 节点，绕过 prmem）

- 实现：`rules.c`（本目录）里的 `ksu_make_types_permissive()`：
  - 通过 kallsyms 解析 `policydb`，遍历 `policydb.p_types` 哈希表找到类型值；
  - 用 `kzalloc` 分配 `struct ebitmap_node`，按 `startbit = value - value % 384` 插入
    `policydb.permissive_map`（排序插入），然后调用 `avc_ss_reset(0)`、
    `selnl_notify_policyload(0)`、`selinux_status_update_policyload(0)`、
    `selinux_xfrm_notify_policyload()`。
  - 注意：这里没有用内核的 `ebitmap_set_bit()`，因为它会 `pzalloc(&selinux_pool)`；本机
    prmem 的 free pages 为 0，动态 prmem 分配会失败。
- 已设为 permissive 的类型：`shell`(1160)、`system_server`(1172)、`zygote`(1225)、
  `installd`(780)；`artd` 类型不存在。
- 验证：
  - `setprop ctl.start mygote` 从失败（rc=1）变为成功（rc=0）；`getenforce` 仍为 Enforcing。
  - `/sys/fs/selinux/access` 查询：system_server→zygote(process) flags=1、shell→init flags=1、
    untrusted_app flags=0。
  - `ksud soft-reboot` 成功（sys.boot_completed 0→1，~20s）；或手动
    `stop; sleep 10; ksud post-fs-data; start; ksud services` 也能成功。
  - Zygisk Next：`zygiskd status` → `zygote_states:3`，zygote64 与 system_server 的 maps 里
    有 `libzygisk.so`、`zygisk_lsposed/zygisk/arm64-v8a.so`。
  - LSPosed 的 `lspd` 进程运行；LSPosed manager APK 已安装（org.lsposed.manager）。

### 未完成 / 问题

1. **LSPosed 未激活**：LSPosed manager 首页显示“未安装 LSPosed 未安装”，`service list` 里没有
   LSPosed 服务。`lspd` 的 verbose 日志基本为空（只写了 `Logd maybe crashed
   (err=Connection refused)`，之后不再输出）。
2. **模块 sepolicy.rule 没应用**：`ksud post-fs-data` 日志：
   `ksud::sepolicy: apply sepolicy batch failed: ksuctl failed: Function not implemented (os error 38)`
   （`handle_sepolicy` 还是 stub）。内核日志有
   `SELinux: Context u:object_r:unshare_lock_file:s0 is not valid (left unmapped).`（zn-daemon）。
   缺少的类型：`unshare_lock_file`（Zygisk Next）、`lsposed_file`（LSPosed）。
3. **策略重载失败**：用 magiskpolicy 生成的 `policy_ksu.bin`（1,332,076 字节）经
   `security_load_policy` 加载返回 `-ENOMEM`；本机 prmem `free pages:0`（`pmalloc` 无法在运行时
   分配），且失败路径会泄漏已分配的 prmem。原策略 1,036,269 字节。
4. **软重启后 logd 异常**：`logcat` 为空/挂起，`setprop ctl.restart logd` 后恢复。
   `waitsys` 在本机跑不起来：`cannot locate symbol "_ZN7android7IBinder11getDebugPidEPi"`，
   软重启没有等待 servicemanager 清理旧服务；已用“stop 后 sleep 10”手动规避一次。
5. Zygisk Next `hook_mode:255`、`dump-zn` 的 `Injected Processes: 0`；但 zygote 注入正常，
   参考 Zygisk Next issue #387，这个计数不代表 app 注入失败（模块可能自行卸载）。

### 下一步

- 实现不依赖 prmem 的 `add_type` / `add_rule`（kmalloc 版）：至少添加
  `unshare_lock_file`、`lsposed_file` 两个类型及其规则；之后再加 `ksu` 域和
  `permissive ksu`，让 `setup_selinux("u:r:ksu:s0")` 成功。
- 或者在 module 里解析并应用 `/data/adb/modules/*/sepolicy.rule`（`handle_sepolicy`）。
- 排查 LSPosed：先确认 Zygisk Next 是否真的把 LSPosed 框架注入 app 进程；再看
  `lspd` 的 BridgeService 是否拿到 `LSPosed` 服务。

## 第二次尝试（kmalloc 策略编辑器，2026-12-26 23:05 起）

- 新增 `sepolicy.c`：不依赖 prmem，全部用 kmalloc/kvmalloc 实现
  `add_type`（新增 type + 扩展 type_attr_map / type_val_to_struct /
  sym_val_to_name[SYM_TYPES] + 更新所有 role 的 types ebitmap）、
  `add_typeattribute`（含约束 ebitmap）、`set_type_state`（permissive_map）、
  `add_rule`（自己实现 avtab 哈希/查找/插入，kmalloc 节点）。
- `rules.c`：尝试添加 `unshare_lock_file`、`lsposed_file`、`ksu`、`ksu_file` 类型及
  module sepolicy.rule 中的规则，同时保留 shell/system_server/zygote/installd/ksu
  permissive。
- 产物：`kernelsu_signed_route1_policy.ko`（5,414,714 字节）。
- **结果：模块一加载设备就重启**（job 里多次 `device not found`，之后设备直接从 USB
  消失）。`ksu_dbg_work.log` 里只有上一次 permissive 版模块的旧日志，没有新模块的
  `R1 add_type` 日志，说明在 `apply_kernelsu_rules()` 早期就 panic 了（日志未 flush）。
- 可疑点：
  1. 在系统运行中直接改 policydb（数组指针/nprim/avtab），没有持有
     `policy_rwlock`（services.c 里的 static rwlock，可在 kallsyms 中查）。
  2. 可能是 add_type 的数组替换/哈希插入或 avtab 节点插入的 bug。
- 待设备恢复后：先只做 `add_type` 单步测试（并持有 policy_rwlock），再逐步加规则；
  用 `/sys/fs/pstore` 或 ksu_log 定位。
- 已做的安全修正（2026-12-26 23:37，设备离线期间）：
  - 解析 `policy_rwlock`，在 `apply_kernelsu_rules()` 中用 `write_lock_irqsave` 包住全部策略修改；
  - 数组分配由 `kvmalloc(GFP_KERNEL)` 改为 `kmalloc(GFP_ATOMIC)`（避免在关中断上下文睡眠）；
  - 模块已重编并签名：`kernelsu_signed_route1_policy_lock.ko`（5,416,010 字节）。
  - 注意：设备离线前的失败不一定就是策略编辑导致的，也可能是 cl_root 自身在反复失败时
    触发重启（当时多个 round 的 `add_key` 返回 EACCES，模块未必真正加载过）。

## 2026-12-27 01:20 更新：COW 方案跑通

- 直接改现有策略内存只读：`struct prmem_pool selinux_pool` 的类型是 `ro_recl`，页面被
  `set_memory_ro` 保护。之前在 `add_type` 写 `p_types.table->htable` 直接 Oops（写只读内存）。
  `set_memory_rw` 对 prmem 返回 -EINVAL；`__change_prmem_common` 返回 0 但页面仍是只读，
  原因未明，最终放弃改页权限。
- 改为 **COPY-ON-WRITE**（`sepolicy_cow.c`，当前 WSL 树里的 `selinux/sepolicy.c`）：
  - 新增 type 时复制 `p_types` 哈希表（新 kmalloc 哈希表 + 新桶 + 目标桶节点）、`p_roles`
    哈希表及所有 role_datum（含 `types` ebitmap 节点，自己用 kmalloc 节点重建），并替换
    `type_attr_map`/`type_val_to_struct`/`sym_val_to_name[SYM_TYPES]` 数组。
  - `add_rule` 复制 `te_avtab.htable` 指针数组，插入时把目标桶节点链深拷贝到 kmalloc。
  - `add_typeattribute` 只更新新 type 的 `type_attr_map` 条目，**跳过 constraint ebitmap**
    （原实现会写只读的 constraint_expr）。
  - 所有 ebitmap 修改是整条链复制到 kmalloc 后再改，不写 prmem。
- 单步验证（`kernelsu_signed_route1_min.ko`）：`add_type unshare_lock_file` 成功，`chcon` 到
  `u:object_r:unshare_lock_file:s0` 成功，`/sys/fs/selinux/access` 接受该上下文。
- 完整版（`kernelsu_signed_route1_cowfull2.ko`，5,423,234 字节）：
  - 日志：`unshare_lock_file=2776`、`lsposed_file=2777`、`ksu=2778`、`ksu_file=2779`；
    规则应用（`nsfs` 类型不存在，2 条 zygote→nsfs 规则被跳过）；`avc_ss_reset ok`。
  - `su` 进程上下文变为 `u:r:ksu:s0`，`getenforce` 仍 Enforcing；
    `setprop ctl.start mygote` rc=0；`setprop ctl.stop logd` rc=0（logd 被 init 立即拉起）。
  - `ksud soft-reboot` 能完成，Zygisk Next `zygote_states:3`。
- 同时修复了一个模块自身的 4.14 shim bug：`__arm64_sys_close/__arm64_sys_setns/__arm64_sys_unshare`
  通过函数指针调 `SyS_close` 等，和内核 CFI 类型不匹配；触发时 HISEC 报
  `CFI failure (target: SyS_close)` 并触发 blackbox 重启。已加 `__nocfi`（保存为
  `shims414.c.fixed`，本地模块树已应用，**未提交**）。

### Zygisk Next 注入验证（`zygisk_probe` 临时模块）

- 用 Magisk Zygisk API 写了一个最小模块（`<local-work-dir>\zygprobe\`，`probe.cpp` +
  `arm64-v8a.so`），在 `onLoad/preApp/postApp/preServer/postServer` 里写 logcat/文件/属性。
- 结果：
  - 日志确认 Zygisk Next 加载了 `zygisk_lsposed` 和 `zygisk_probe` 64 位（32 位只有 lsposed）；
  - 多个 app 进程（com.huawei.recsys、com.huawei.hiai、com.android.settings 等）都触发了
    `preAppSpecialize` + `postAppSpecialize`（logcat 的 `ZYGPROBE`）；
  - system_server 触发了 `preServerSpecialize`；`postServerSpecialize` 也执行了
    （探针设置的属性 `zygprobe.server=post` 可见，但 system_server 里写
    `/data/system/zygprobe_server.log` 失败）。
- 说明 Zygisk Next 的 app / system_server 回调链路本身是通的。
- 探针模块已从设备删除（`/data/adb/modules/zygisk_probe`）。

### LSPosed 仍然未激活（原因不在 SELinux）

- 设备上安装的是 LSPosed 2.2.3 (7987)。system_server 里的 LSPosed 框架已经跑起来
  （logcat tag `LSPosedFramework`，uid 1000），但报：
  - `Fail to get bridge for system server, try again in 1s` ×3 →
    `Failed to get system server binder, system server initialization failed`。
- 同时 lspd 侧：
  - `LSPSystemServerService: starting new bridge` 后马上 NPE：
    `Attempt to invoke interface method 'void android.os.IBinder.linkToDeath(android.os.IBinder$DeathRecipient, int)' on a null object reference`
    （`LSPSystemServerService.d`，混淆行号 46）；
  - 之后 `no response from bridge, retry in 1s` ×3。
- 试过：先 `killall lspd` 再在 zygote 启动前手动起 lspd（甚至在 `start` 前等 30s），
  但 `serial` 服务最终仍是 `android.hardware.ISerialManager`，system_server 仍拿不到 bridge。
- 结论：失败点在 LSPosed 自己的 `LSPSystemServerService.startBridge()`（NPE）和 `serial` 代理
  时序，不是 sepolicy。可能需要换 LSPosed 版本（如官方 1.9.x）或修 lspd 的 startBridge。
- 另试过在 stop 后重启 servicemanager 清掉旧 `serial` 条目再起 lspd，结果设备直接重启
  （root 丢失，未拿到新 pstore 结论）。此路暂时不要再用。

## 2026-12-27 02:00 更新：规则之前其实没生效（avtab_hash 少了 final mix）

- **关键 bug**：`km_avtab_hash` 只抄了 `mix()`，漏了内核 `avtab_hash()` 末尾的 finalization：
  `hash ^= hash >> 16; hash *= 0x85ebca6b; hash ^= hash >> 13; hash *= 0xc2b2ae35; hash ^= hash >> 16;`
  因此规则被插进了错误的桶，内核查不到；之前访问查询里
  `shell→lsposed_file`、`zygote→zygote capability`、`init→ksu` 的 allowed 都是 0，
  只有 permissive_map 生效。`system_server→system_server process execmem` 也因此没有
  execmem 位，LSPosed 的 `shouldSkipSystemServer()` 会直接跳过 system_server。
- 已在 `sepolicy_cow.c` 补上 finalization，重编为 `kernelsu_signed_route1_cowfull3.ko`
  （5,423,266 字节），待设备重新注入后验证 allowed 位。
- 另发现 cl_root 的 add_key 阶段受 `ring_serial` 保护，KASLR 布局不同 boot 下
  `builtin_trusted_keys VA > LMAP` 条件可能失败（日志里没有 `perm`/`add_key` 行，
  直接 `finit_module ENOKEY`），这是 exploit 的 KASLR 概率问题，只能换 boot 重试。

### LSPosed 版本排查

- 2.2.3 (7987) 的 lspd 在 `LSPSystemServerService.d()` 里 `getService(...).linkToDeath`
  没有判空（反编译确认）；`d()` 会调用 `nativeStartBridge()` 再 `getService(...)`，
  拿不到服务就 NPE。这条路径在我们的流程里每次都触发。
- 换成官方 LSPosed **1.9.2 (7024)**：
  - 安装时必须手动补 `zygisk/arm64-v8a.so` 和 `zygisk/armeabi-v7a.so`（来自
    `lib/*/liblspd.so`；`customize.sh` 里做的，我们直接解压 zip 所以漏了），否则
    Zygisk Next 日志是 `loaded 0 zygisk module(s)`。
  - 1.9.2 把 `lspd` 自己的 manager 模块写进 DB（`modules` 表 mid=1，`enabled=0`），
    `ConfigManager.shouldSkipSystemServer()` 要求存在
    `scope.app_pkg_name='system' AND modules.enabled=1` 的模块才注入 system_server；
    新库默认没有，所以会把 system_server 跳过。已把 `/data/adb/lspd/config/modules_config.db`
    改成 `modules(1).enabled=1` + `scope(1,'system',0)`（`config_v223` 是旧 2.2.3 配置备份；
    旧库结构与 1.9.2 不兼容，1.9.2 读会报 `no such table: configs`）。
  - 1.9.2 lspd 注入失败后会调 `maybeRetryInject()` → `ctl.restart zygote_secondary`，
    本机这会导致 system_server 也重启（01:40:00 的 system_server died 即由此触发）。
  - 1.9.2 的 64 位 zygisk lib 确认被 Zygisk Next 加载：`loaded 1 64bit zygisk module(s)`。
  - system_server maps 里有 lsposed 的 .so，但 bridge 一直 `no response from bridge`；
    待 cowfull3 修好 execmem 规则 + 1.9.2 的 system scope 条件后重测。

- 修好 hash 后加载 `cowfull3` 立刻重启（模块状态 Loading 后设备离线）。原因：`km_get_avtab_node`
  在 base policy 里找到同 key 的规则节点后直接改 `node->datum`，而 base 节点在只读 prmem；
  改成总是分配新的 kmalloc 节点并复制原 datum 再插入（allowed/auditallow 由内核 OR，
  auditdeny 由内核 AND，语义不变）。重编为 `kernelsu_signed_route1_cowfull4.ko`
  （5,423,506 字节），待重新注入验证。

## 2026-12-27 02:50 更新：cowfull4 规则生效；LSPosed 1.9.2 卡在 dex 加载

- `cowfull4` 加载成功，规则确认生效（`/sys/fs/selinux/access`）：
  - `shell→lsposed_file file` allowed=0xffffffff；`shell→ksu_file file` allowed=0xffffffff；
  - `init→ksu process` allowed=0xffffffff；`system_server→system_server process` allowed=0x2257ffd
    （已包含 execmem 位 0x02000000）。
- LSPosed 1.9.2 的 `shouldSkipSystemServer()`：execmem 检查通过后，还要求存在
  `modules.enabled=1` 且 `scope.app_pkg_name='system'` 的模块。已把 config DB 的
  `modules(mid=1, lspd).enabled=1` 和 `scope(1,'system',0)` 写入。
- LSPosed 1.9.2 的 `dexObfuscate` 默认 true。配置存在 `configs` 表，键为
  `module_pkg_name='lspd',user_id=0,group='config',key='enable_dex_obfuscate'`，值是 Java
  序列化的 Boolean。自己构造 blob 时 Boolean 的 serialVersionUID 必须是
  `0xcd207280d59cfaee`（-3665804199014368530）；用错 UID（如 0x87E29E3D923C301C）会让 lspd
  启动时 `InvalidClassException` 直接退出。已写入 `Boolean.FALSE`（blob 见
  `<local-work-dir>\lspcfg4_modules_config.db`）。
- 现状：system_server 的 LSPosed 模块现在能找到 bridge 并尝试加载 dex，但失败：
  - dexObfuscate=true（默认）：期望 `aDJQxTyonSdJwQJZADNb.bHi.BridgeService`；
  - dexObfuscate=false：期望 `org.lsposed.lspd.service.BridgeService` / `org.lsposed.lspd.core.Main`；
  - 两种都报 `ClassNotFoundException ... on path: DexPathList[[dex file "InMemoryDexFile[cookie=null]"], ...]`，
    即 system_server 里的 InMemoryDexClassLoader 没有成功载入 lspd 发来的 framework/lspd.dex
    （1.9.2 的 framework/lspd.dex 154,208 字节有效，sha256 匹配 zip）。随后 lspd 仍是
    `no response from bridge`。
  - 对比：2.2.3 的 framework.dex 能载入（它卡在 lspd 自己 `startBridge` 的 NPE）。因此剩下的
    问题是 **1.9.2 的 SharedMemory/fd → InMemoryDexClassLoader 路径在这台设备上失败**。
- 设备当前：cowfull4 已加载，root 可用（`u:r:ksu:s0`）；LSPosed 模块/管理器已换成 1.9.2；
  2.2.3 备份在 `lsposed223_backup.tar`，旧配置在 `/data/adb/lspd/config_v223`。

## 2026-12-27 03:20 结论：LSPosed 在当前鸿蒙/Maple 环境不可行

- 重试 **LSPosed 2.2.3 (7987)**（配置库补上 `modules/modules_state/scope` 的
  `lspd`+`system` 行）：规则修好后 system_server 模块能拿到 bridge 并开始加载 dex，但：
  - system_server 报 `ClassNotFoundException: ZYRy.wp.OCSq.q.psq.xnpL.BridgeService`，
    DexPathList 为 `InMemoryDexFile[cookie=null]`；
  - 随后 reference-collector 线程在 `DexFile.finalize` → `maple::DexFile_closeDexFile`
    → `maplert::ClassLoaderImpl::UnRegisterMplFile` → `libdexfile.so` 处 SIGSEGV
    （fault addr 在已 unmap 区间），system_server 反复崩溃重启
    （29899 → 30134 → 30632，至少 2 次）；
  - lspd 2.2.3 在 `LSPSystemServerService: starting new bridge` 后
    `Fatal signal 11 (SIGSEGV) SEGV_MAPERR fault addr 0x0`（pid 5886, Thread-2）
    退出，即原来的 startBridge NPE 变成 native 崩溃，lspd 无法完成握手。
- **LSPosed 1.9.2 (7024)**（`dexObfuscate=false`，config 表里
  `enable_dex_obfuscate=Boolean.FALSE`）：system_server 模块同样
  `InMemoryDexFile[cookie=null]` → `ClassNotFoundException org.lsposed.lspd.service.BridgeService`；
  `Context::InitHooks` 报 `Failed to get cookie`（`DexFile.mCookie` 为 null）。
- 关键对照实验（在设备上以 root 跑 `app_process`，同一个 `framework/lspd.dex`）：
  - `InMemoryDexClassLoader(ByteBuffer.allocateDirect(...), parent)` → 成功加载
    `org.lsposed.lspd.service.BridgeService`；
  - `MappedByteBuffer READ_ONLY`（PROT_READ 映射）→ 成功；
  - `SharedMemory.mapReadOnly()`（ashmem、只读）→ 成功；
  - LSPosed 的 readDex 逻辑（`SharedMemory.create(null, in.available())` +
    `Channels.newChannel(in).read(buf)`）→ avail=154208、read=154208 → 成功；
  - JNI `NewDirectByteBuffer(addr, size)` + `ClassLoader.getSystemClassLoader()`
    作为 parent → 成功。
  即 **该机型 Maple ART 的 InMemoryDexClassLoader 本身可用**，失败只发生在
  system_server 的 postServer 加载路径/环境，与 SELinux、dex 文件、fd 传递、buffer
  生命周期都无关。
- 另外验证过：LSPosed 1.9.2 模块 `.so` 的 `PreloadedDex` 析构函数（0x1070c，`b munmap@plt`）
  补丁成跳过 munmap 后，system_server 的 `/proc/<pid>/maps` 里确实留下
  `r--s /dev/ashmem (deleted)` 0x26000 映射，且通过 `/proc/<pid>/mem` 读出的开头是
  `dex\n038\0...`（内容正确），但 InMemoryDexFile 的 cookie 仍是 null；
  说明不是 buffer 被提前 unmap 导致。
- **最终结论（就本次目标而言）**：
  - 路线 1 的 sepolicy 编辑/加载、`u:r:ksu:s0`、allow 规则全部可行且已验证；
  - `ctl.start/ctl.stop` 可行（已验证）；
  - Zygisk Next（1.5.3-880）可行（Zygisk 探针模块、system_server 的 preServer/postServer
    均已验证）；
  - **LSPosed 在当前华为 nova 5 / HarmonyOS 2.0.291（Maple ART）上不可行**：1.9.2 和 2.2.3
    都在 system_server 加载框架 dex 时得到 `cookie=null`，且 2.2.3 额外触发 lspd 崩溃和
    system_server 的 DexFile finalize 崩溃。该问题在 LSPosed 侧（Maple 兼容性/加载路径），
    不是 SELinux/root 能修的。
- 设备当前：`cowfull4` 已加载（root 可用，`u:r:ksu:s0`）；LSPosed 1.9.2 模块
  （`zygisk/arm64-v8a.so` 为跳过 munmap 的补丁版）+ 1.9.2 管理器 + 1.9.2 配置
  （`enable_dex_obfuscate=false`、`lspd` 模块 enabled + scope `system`）；
  system_server 稳定（未再崩溃重启）。2.2.3 的模块/配置备份在
  `/data/local/tmp/lsposed223_backup.tar`、`/data/local/tmp/lsp192_module_backup.tar`、
  `/data/local/tmp/cfg223mod.tar`、`/data/local/tmp/cfg192_backup.tar`。

### 设备稳定性

- 多次 `cl_root` 尝试偶尔会让设备重启（exploit 自身风险）；有一次重启后的 pstore 显示
  `Kernel panic - not syncing: Attempted to kill init! exitcode=0x00007f00`，那一次 boot 的
  console 里没有 KernelSU 日志，具体诱因未完全确认，很可能是 exploit 副作用。

## 构建/签名

- 构建：`cd /home/commandprompt/k414 && make ARCH=arm64 CC=clang CROSS_COMPILE=aarch64-linux-gnu- LD=ld.lld CLANG_PREBUILTS_PATH=/usr/lib/llvm-18/ M=/home/commandprompt/k414-mod/ksu modules`
- 签名：`openssl cms -sign -binary -noattr -in kernelsu.ko -signer cert.pem -inkey key.pem -outform DER -out sig.der`，
  追加 `sig || 00 00 02 00 00 00 00 00 || len(be32) || "~Module signature appended~\n"`。
- 当前产物：`kernelsu_signed_route1_perm2.ko`（5,372,690 字节）。
- 设备当前运行该模块（shell/system_server/zygote/installd permissive）。
- 日志：模块 ksu_log 在 `/data/local/tmp/ksu_dbg_work.log`（`R1 ` 开头）。

## 2026-12-27 03:44–04:19：persist.mygote.* 实验后数据恢复模式 → bootloop → recovery 恢复

- 目标：通过关闭 mygote（`persist.mygote.ss.disable=1`）和 `persist.mygote.disable=1` 让 system_server 不再使用 Maple，以便 Xposed/LSPosed 注入系统框架。
- 操作：设置上述两个持久属性后做软重启。
- 结果与恢复顺序：软重启后进入**数据恢复模式**；在数据恢复模式里选择**关机**，随后陷入 **bootloop**；按键进入 **recovery**，经过多次**工厂级重置**并**清理 cache**，系统才恢复。这两个属性存放在 `/data/property/persistent_properties`，恢复出厂会把它们清掉。
- 恢复后确认 `mygote`/`zygote` 序列正常、`persist.mygote.ss.disable` 与 `persist.mygote.disable` 为空、`ro.maple.ss.only=1`。
- 结论：改动 `persist.mygote.*` 后设备没有进入过正常系统，system_server 的运行时到底有没有切换**无法观察**——既不能断言“不会切”，也不能把这条当作可用的切换方案。以后不要动 `persist.mygote.*`、mygote 或 ramdisk 配置。
