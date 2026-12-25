# SEA-AL00（nova 5 / Kirin 810）提权可行性结论

> 原始记录，写于无 root 时期，未经改写。正文中的本地路径指向研究时的原始位置；整理后的结论见 `../02-security-architecture.md`、`../05-kernel-exploit.md` 和 `../07-lessons-and-references.md`。

**日期**：2026-11-13
**设备**：华为 nova 5 `SEA-AL00`，Kirin 810（`orlando`），HarmonyOS 2.0 `102.0.0.291`
**内核**：`4.14.116 #1 SMP PREEMPT Thu Jan 19 21:40:29 CST 2023`
**身份**：`uid=2000(shell)`，SELinux enforcing，bootloader 锁定

> **2026-12-26 更新**：本文写于 2026-11-13，当时设备**无 root**（身份是 `uid=2000(shell)`）。现在设备已通过 late-load `kernelsu.ko` 拿到 `su`（uid 0 + 全部 caps，SELinux 域仍是 `u:r:shell:s0`、Enforcing）。旧 `xqsu` root（CapEff=0）的“dmesg/kallsyms/sysfs/块设备读全拒”结论**已不适用于当前 root**；当前 root 的实测能力/限制见 §1.2.1。

---

## 一句话结论

**在「无 root、无写入通道、无内核地址泄漏」这三个前提同时成立时，本机不可提权。**
不是没找到方法，而是这三种能力恰好构成了一个闭合的三角，任意一个都能打破僵局，但本机三个都没有。

---

## 一、本机到底封住了什么（全部实测）

### 1.1 内核地址：无任何可读通道

| 通道 | 结果 |
|---|---|
| `/proc/kcore` | **不存在**（`CONFIG_PROC_KCORE` 未编译，用设备上可读的 `/proc/config.gz` 确认） |
| `perf_event_open` | `perf_event_paranoid=3`，在 `core.c:10342` 首道检查即 `EACCES`，**全类型无例外** |
| `/proc/kallsyms`、`/proc/kmsg`、`dmesg` | SELinux 全拒 |
| `/proc/iomem`、`/proc/kpageflags`、`/proc/vmallocinfo` | SELinux 全拒 |
| `/sys` 目录遍历 | **被封死**（`find /sys/kernel -type f` 返回 0 个文件） |
| `/proc` 根目录 16 个可读文件 | 全扫，**零内核指针** |
| `/dev` 可写节点（mali0/binder/hwbinder/ashmem） | ioctl 面逐个枚举审计，**无指针** |
| zrhung `GET_STACK`（`/dev/hwlog_exception` + `ioctl 0xAB09`） | 唯一可用的内核栈读口，但 120+ 样本证明**只裸打印栈顶哨兵** `0xffffffffffffffff` |
| pstore / `console-ramoops` | 只有**上一次启动**的日志，且仅 panic 时写 |

**唯一可用的泄漏能力**：KernelSnitch（futex 哈希计时侧信道），
纯用户态、11~29 秒、唯一解、24/24 可证伪验证，稳定泄漏当前启动的 `mm_struct` 地址。
但它漏的是 `mm`，**不是栈或 task**。

### 1.2 写入通道：无

| 通道 | 结果 |
|---|---|
| `fastboot oem unlock` | **命令不存在**（`FAILED (remote: 'invalid command')`） |
| `oem get-bootinfo` | 只返回 `locked`，OEM 命令面被整体裁剪 |
| USB 1.0 / COM1.0 下载模式 | **已熔断**，短接 + 三档位工程线两次实测失败 |
| `/proc/kcore` 写入 | 不存在 |
| `/dev/block/by-name/*` | 全部 `Permission denied`（旧 `xqsu` root 的结果；当前模块 `su` root 能读 `/dev/block/by-name/nvme`，见 §1.2.1） |

### 1.2.1 2026-12-26 更新：当前 root（模块 `su`）的能力边界

当前 root 来自 late-load 的 `kernelsu.ko`（sucompat / GRANT_ROOT），不是旧的 `xqsu` su daemon：

```
su -c id  ->  uid=0(root) ... context=u:r:shell:s0
CapEff/CapPrm = 0000007fffffffff（全部 caps）
getenforce -> Enforcing
```

实测可用（2026-12-26）：

- `dmesg`；`/proc/kallsyms`（可读，地址仍为 0，因 `kptr_restrict=2`）；`/proc/iomem`；`/sys/kernel`
- `/data/system`、`/data/data` 列举
- `/dev/block/by-name/nvme` 读（`dd ... of=/dev/null bs=1 count=1` 成功）
- `chcon u:object_r:system_file:s0` 到 `/data/local/tmp/...`
- `mount -t tmpfs none /data/local/tmp/...`（临时 mount 成功，测完已 umount）
- `kill -0 1` 返回 0
- 写 `/data/adb`、安装 `/data/adb/ksud`、管理器 root shell

仍然受限：

- `setenforce 0` → `Invalid argument`：内核 `CONFIG_SECURITY_SELINUX_DEVELOP` 未开，`selinux_enforcing` 常量折叠；SELinux 仍 Enforcing。
- SELinux 域仍是 `u:r:shell:s0`：policy 里没有 `ksu` type；4.14 的 `apply_kernelsu_rules()` / sepolicy 编辑是 stub；`setup_selinux("u:r:ksu:s0")` 失败 → 需要 su/ksu 域的操作仍会被拒。
- `/` 是 `/dev/block/dm-6 erofs ro`（dm-verity）；`/system` 不是独立 mount，`mount -o remount,rw /system` 报 `not in /proc/mounts`；不能改 `/system`、`/vendor`。
- 内核层：`kptr_restrict=2`（kallsyms 地址 0）、`perf_event_paranoid=3`（perf 拒）、`/proc/kcore` 不存在、`CONFIG_MODULE_SIG_FORCE=y`（模块签名强制）。
- 未测/可能被域策略拒：`ptrace` 其他域、`insmod`（kernel_load_module）、改 SELinux policy/其他 label、写真实块设备分区。

结论：当前 root 对日常 root、模块、管理器、读数据、读块设备、`mount tmpfs` **够用**；对 permissive、真正 su 域、改 SELinux policy、改 system/vendor、加载模块、`ptrace` 其他域 **不够**。后两者需要 **sepolicy 编辑/加载（方案 1）** 或 **内核 AVC 绕过（方案 2）**。旧 §1.1/§1.2 的“全拒”是旧 `xqsu` root（CapEff=0），**不要套到当前 root**。

### 1.3 降级：`vrl` 是 bootloader 级硬约束

三次实测，全部被拒：

| 方式 | 结果 |
|---|---|
| dload 强刷 EMUI 9.1.1.185 | 「**升级包版本号信息校验失败**」 |
| HiSuite Proxy v3.0 + 10.x | 卡在「**刷入Recovery**」被拒 |
| HiSuite 官方回滚 | 只能到 102（**这是官方支持范围的下限**） |

**第二条最有信息量**：HiSuite 的恢复流程会**先替换 recovery 分区**再用新 recovery 刷系统，
所以「刷入Recovery 被拒」证明 **`vrl` 检查位于引导链最底层，连 recovery 都不允许写入更旧的镜像**。

失败都是**干净的**：设备保持 `verifiedbootstate=green`、分区完整性 `=2`。

---

## 二、我们踩过的坑（这部分最有价值）

以下每一条都是**我们自己先做错了、后来用实测推翻的**。按同样的路走会浪费大量时间。

### 坑 0（最重要）：`config_target_2023-04` 不是权威 config

**2026-11-13 晚更正**：那份 config 与设备二进制里嵌的 IKCONFIG 有实质不一致，
不能当权威依据。真正权威的是 `kernel.raw` 偏移 `28957338` 处的嵌入式 IKCONFIG
（`IKCFG_ST`…gzip…`IKCFG_ED`）。解压产物：

```
firmware_analysis/_ikconfig_2023_extracted.txt   176,625 字节，5,218 项
```

实测不一致 19 处，其中**实质冲突 5 处**：

| 选项 | 旧 config | 二进制实际 |
|---|---|---|
| `CONFIG_DEBUG_SPINLOCK` | n | **y** |
| `CONFIG_HW_BINDER_SCHED` | n | **y** |
| `CONFIG_MPTCP` | n | **y** |
| `CONFIG_SCHEDSTATS` | n | **y** |
| `CONFIG_HW_VIP_SEMAPHORE` | y | 缺失 |

**教训：用 `CONFIG_XXX` 搜索前先确认选项在 4.14 里的真名。**

栈保护在 4.14 叫 **`CONFIG_CC_STACKPROTECTOR`**，不是 `CONFIG_STACKPROTECTOR`。
用后者 grep 会得出"**没有栈保护**"的完全错误结论——我们就这么错过了。

## 二·补、本机防护矩阵（以二进制 IKCONFIG 为准）

这是评估任何公开 LPE 的**基准表**，请务必以此为准。

### 存在的防护（选漏洞时逐条对照）

| 选项 | 值 | 影响 |
|---|---|---|
| `CONFIG_ARM64_PAN` | y | 用户态内存不能当内核访问 |
| `CONFIG_RANDOMIZE_BASE` | y | 镜像 slide 每次启动随机 |
| `CONFIG_RANDOMIZE_MODULE_REGION_FULL` | y | 模块区独立随机 |
| `CONFIG_STRICT_KERNEL_RWX` | y | 代码/只读段不可写 |
| `CONFIG_HARDENED_USERCOPY` | y | copy_*_user 边界检查 |
| `CONFIG_SLAB_FREELIST_RANDOM` | y | freelist 随机化 |
| `CONFIG_REFCOUNT_FULL` | y | 引用计数溢出检查 |
| **`CONFIG_CC_STACKPROTECTOR_STRONG`** | **y** | **栈 canary 开着且最强档** |
| **`CONFIG_DEBUG_SPINLOCK`** | **y** | spinlock magic `0xdead4ead` 约束 |
| **`CONFIG_CFI_CLANG` + `CONFIG_LTO_CLANG`** | **y（强制）** | **55,821 个 `.cfi` 符号；"覆盖函数指针跳 ROP" 范式全部失效** |
| `CONFIG_PANIC_ON_OOPS` | y | **任何 oops 直接重启，无隔离** |
| `CONFIG_SECURITY_PERF_EVENTS_RESTRICT` | y | `perf_event_paranoid=3` |
| SELinux | enforcing | 大量接口被拒 |

### 不存在的防护（剩余可利用面）

| 选项 | 状态 | 含义 |
|---|---|---|
| `CONFIG_VMAP_STACK` | 未设 | 内核栈在线性映射里 |
| `CONFIG_SLAB_FREELIST_HARDENED` | 未设 | freelist 无加密 |
| `CONFIG_DEBUG_LIST` / `CONFIG_DEBUG_OBJECTS` | 未设 | 链表/对象无额外校验 |
| `CONFIG_INIT_ON_ALLOC` / `INIT_ON_FREE` | 不存在 | 4.14 无此功能 |
| `CONFIG_USERFAULTFD` | 未设 | 堆喷支柱之一缺失 |
| **`CONFIG_SYSVIPC`** | **未设** | **无 shmget/msgget，经典堆喷支柱之二也缺** |
| `CONFIG_USER_NS` | 不存在 | 无 namespace 提权 |
| `CONFIG_SLAB_MERGE_DEFAULT` | 默认开 | 跨 cache 合并 |
| `CONFIG_BPF_SYSCALL` | **y** | BPF 可用 |
| **`CONFIG_HKIP_ADDR_LIMIT_PROTECTION`** | **未编译** | 华为的 addr_limit 变量级保护没生效 |
| **`CONFIG_HKIP_PROTECT_CRED`** | **未设** | cred 无变量级校验 |

### 由此推出最优利用范式

**「任意写 → 改 `addr_limit` 为 `KERNEL_DS` → 任意读写 → 扫内存改 `cred`」**

这条范式同时绕开本机全部硬防护：

- 不碰函数指针 → **绕过 CFI**
- 不需要预先知道写哪里 → **绕过 KASLR**
- 不走栈溢出 → **绕过 canary**
- `addr_limit` 是**数据字段**，CFI 不校验数据
- `KERNEL_DS` 之后 `copy_*_user` 可读写任意内核地址，**PAN 也不拦**（uaccess 正常打开）
- `HKIP_PROTECT_CRED` 未设 → cred 可直接改字段

**唯一缺的是"第一个任意写"从哪来。**

### 坑 1：「lock=0 抑制崩溃」这个二值判据是错的

早期结论：`lock=0` 时设备存活、非零时 panic，所以能定位覆盖点。

**推翻了**：`bsend+0` 和 `bsend+0x41414141` **都会存活**，而三种不同取值**全崩在同一个地址 `0x2`**。
说明 stamp 根本没落到 `waiter->lock`。**「存活 vs 崩溃」不能当作判据**，必须先有一个可解释的崩溃地址。

### 坑 2：「走查是抽奖」——不是随机的，是我们参数错了

MRX 的注释说 `The walk is a lottery`，我们也一度相信。
**真实原因**：`rtmutex.c:586`

```c
if (rt_mutex_waiter_equal(waiter, task_to_waiter(task)))   // 等价于 waiter->prio == task->prio
        if (!detect_deadlock) goto out_unlock_pi;          // 静默提前返回
```

`waiter->prio` 是我们 stamp 的。**我们填了 `0x100`，而 `task->prio` 永远在 `[0,140)`** ——
两者经常相等，走查就在读 `waiter->lock` **之前**静默返回。

⇒ 改成 `prio = 0x7fffffff`（`task->prio` 不可能等于它）后，
fault 精确落在 `rt_mutex_adjust_prio_chain+0x140`，**走查确认是热的**。
**MRX 用 `0x7fffffff` 不是随便写的。**

### 坑 3：`vmemmap` 是固定的 —— 错

我们曾认为 `VMEMMAP_START = 0xffffffbf00000000` 是编译期常量、不参与 KASLR，
可以跨重启扫 pfn 找假锁。

**推翻了**，源码 `arch/arm64/include/asm/pgtable.h:39`：

```c
#define vmemmap  ((struct page *)VMEMMAP_START - (memstart_addr >> PAGE_SHIFT))
```

`memstart_addr` 正是被 KASLR 随机化的量。已填充区起点 = `VMEMMAP_START + n·16MiB`，
`n ∈ [0,249]` **每次启动重新抽取**。

**而且更糟**：探测未映射地址必然 panic → 必然重启 → n 重新抽。
所以**地址暴力探测在结构上无法收敛**（这推翻了我们自己的"二分 vmemmap"计划）。

> 顺带：KernelSnitch 泄漏的 `mm` 可以把 n 收窄到 10 个候选，
> 但**一旦探测失败重启，这个 n 就作废了**。

### 坑 4：`rb_leftmost = 0` 是安全的 —— 错

`rtmutex_common.h:61`：

```c
w = rb_entry(lock->waiters.rb_leftmost, struct rt_mutex_waiter, tree_entry);
BUG_ON(w->lock != lock);
```

`tree_entry` 在 offset 0，所以 `w` 就是 `rb_leftmost` 本身。
**`rb_leftmost == 0` ⇒ `w == NULL` ⇒ 读地址 `0x38` ⇒ 必崩。** 不是"安全返回 NULL"。

### 坑 5：「换老固件就有明文 bootloader」—— 错

**EMUI 9.1.1 的 `KERNEL` / `FASTBOOT` 同样是加密的**（熵 7.95~7.999，
明文头 `"kernel"` + `"reserved for dieid"`，记录步长 `0x2CC`）。

华为**从 9.1 时代起**就用这套 dieid 绑定格式。任何 update 包里都读不到 bootloader 代码。

### 坑 6：`/sys` 「扫过且干净」—— 其实根本没扫到

我们一度以为 `/sys` 扫完了没问题。实际上 `find /sys/kernel -type f -readable` 返回 **0 个文件**——
SELinux 把目录遍历封死了。**"读不到"和"扫过且干净"是两回事**，这个区别很要紧。

### 坑 7：兄弟机型的符号表可以移植 —— 错

实测 150,336 个共同符号里**只有 2 个偏移相同**，中位差约 452KB。
跨机型符号地址**完全不可移植**。

### 坑 8：MRX-W09 的方案可以照搬 —— 依赖的两个能力本机都没有

MRX 的 `leak_waiter_abs()` 用 **`perf_event_open` + `PERF_SAMPLE_REGS_INTR`** 抓内核寄存器快照拿栈地址；
符号地址来自 **`/proc/kcore`**。

**本机这两个都不存在**（`paranoid=3` / `CONFIG_PROC_KCORE` 未编译）。
⇒ 照搬 MRX 必然失败，不是我们移植得不好。

---

## 三、GhostLock 为什么在这台机器上走不通（含证明）

### 3.1 利用链本身是通的

| 环节 | 状态 |
|---|---|
| 载体（FPSIMD 信号帧，0x200 字节覆盖 waiter） | ✅ 实测标定 `waiter->lock = vreg[13].high` |
| 触发器（`sched_setattr` → deboost 路径） | ✅ |
| 冷走查修复 | ✅ 实测闭环（`+0x140`/`+0x94` 精确吻合） |
| 假锁构造 | ✅ `W+0x60`，`rb_leftmost=W`，`BUG_ON` 自动满足 |
| 写路径 | ✅ `rb_erase` 的 `*(target)=value` |
| **waiter 栈地址 W** | ❌ **唯一缺口** |

### 3.2 为什么必须有 W（这是闭合的，不是"没找到办法"）

假锁的四个约束：

```
*(lock+0x00) == 0                  wait_lock 零 → trylock 成功
*(lock+0x10) == lock-0x18          rb_leftmost 指向 X
*(X+0x38)    == lock               即 *(lock+0x20)==lock，自指
*(lock+0x18) & ~1 != top_task      owner
```

- **若 lock 是我们 stamp 的栈（`W+0x60`）**：四个等式全由我们写入，天然成立。但要 **W**。
- **若 lock 是某个"已知固定地址"**：要求那块内核内存**天然**满足四个等式
  （尤其自指 `*(lock+0x20)==lock`），几乎不可能；而且**拿到写原语之前，
  没有任何手段往内核内存写东西**。

⇒ **鸡生蛋：没有写原语就无法在已知地址伪造假锁，没有假锁就得不到写原语。
唯一出口是让假锁落在"内容由我们决定"的内存上，即被 stamp 的栈，从而必须知道 W。**

### 3.3 W 为什么拿不到

见 §1.1。所有读地址通道关闭，唯一能用的侧信道（KernelSnitch）漏的是 `mm` 不是栈。

**而且 KernelSnitch 无法延伸**：它的原理是 `futex_hash` 的键含 `mm`。
4.14 里唯一以 task 为键的 `pid_hash`，其键是 `(PID号 + 命名空间)`，**与 task/stack 地址无关**。

---

## 四、还剩什么路（都需要外部条件）

| 方向 | 需要什么 | 说明 |
|---|---|---|
| **临时 root** | 一个公开 LPE 或新漏洞 | 一旦有，直接 `dd` 分区 / 改 cred，不用再碰 GhostLock |
| **新泄漏原语** | 未审计的驱动 / 未公开漏洞 | `/dev` 下还有大量节点没逐个审 |
| **能 root 的同型设备** | 一台机器 | 可读 `kpageflags` / `kallsyms`，但**只能解决假锁，不能解决 slide** |

### 关于「临时 root」的优先级判断

如果有任何形式的临时 root，**第一件事不是继续搞 GhostLock**，而是：

```
dd if=/dev/block/by-name/boot of=/sdcard/boot.img
```

然后尝试改 `boot` 加 magisk。这条路比继续啃内核 KASLR **划算得多**。

注意：`boot` 分区有 vbmeta 描述符，改了会破坏 AVB（红字警告），但通常还能启动，
不像锁 bootloader 那样绝对。

---

## 五、有用的实测数据（可直接复用）

### 5.1 分区表（两份固件包逐项一致，78 个分区）

| 分区 | 字节偏移 | 大小 |
|---|---|---|
| `vrl` / `vrl_backup` | `0x880000` / `0x900000` | 各 0.5 MiB |
| `nvme` | `0x1200000` | 5 MiB |
| `oeminfo` | `0x1800000` | 96 MiB |
| `bl2` | `0x3880000` | 4 MiB |
| **`fastboot`** | **`0x1FA00000`** | **12 MiB** |
| `boot` | `0x2C800000` | 25 MiB |
| `eng_system` / `eng_vendor` | `0x2EF00000` / `0x37900000` | 12 / 20 MiB |
| `super` | `0x55000000` | 5592 MiB |

> **`xloader` 不在 GPT 里** —— 它在 UFS 的 **boot LUN**。这就是为什么
> `fastboot` 写坏了还有救、而 `xloader` 一错就是硬砖。

### 5.2 `UPDATE.APP` 条目格式（从字节反推，无文档）

```
+0x00 u32 magic 0x55aa5aa5    +0x04 u32 header_length
+0x08 u32 type=1              +0x0C "HW7x"
+0x14 u32 index               +0x18 u32 payload_size
+0x1C build date              +0x3C entry name
payload_start = header_offset + header_length
next_header   = payload_start + payload_size (+0~2 pad)
```

### 5.3 关键结构布局（源码 + 镜像双核对）

```c
struct rt_mutex {            // DEBUG_SPINLOCK=n，qspinlock
        +0x00 raw_spinlock_t wait_lock;     // 8 (4B lock + pad)
        +0x08 struct rb_root rb_node;
        +0x10 struct rb_node *rb_leftmost;
        +0x18 struct task_struct *owner;
};  // sizeof = 0x20

struct rt_mutex_waiter {
        +0x00 struct rb_node tree_entry;    // 24
        +0x18 struct rb_node pi_tree_entry; // 24
        +0x30 struct task_struct *task;
        +0x38 struct rt_mutex *lock;        // BUG_ON 比较的就是这个
        +0x40 int prio;
        +0x48 u64 deadline;
};  // sizeof = 0x50
```

> MRX 的注释写 `sizeof(struct rt_mutex)==0x30`，那是 `DEBUG_SPINLOCK=y` 的布局。
> **本机是 0x20，不要照抄。**

### 5.4 内核栈几何

- `CONFIG_VMAP_STACK` **未启用** ⇒ 栈是 `alloc_pages_node(...order 2)` + `page_address()`
  ⇒ **线性映射里的连续物理页**
- `THREAD_SIZE = 0x4000`（16 KB，order 2），对齐 16 KB
- 实测同一次启动内 per-cpu swapper 的栈**成块连续**（跨度仅 212 KB）

### 5.5 KASLR 的两个位段（互不重叠，不可互推）

```c
mask = ((1UL << (VA_BITS - 2)) - 1) & ~(SZ_2M - 1);
offset = seed & mask;                 // 镜像 slide：bit 0..36，2 MiB 对齐
memstart_offset_seed = seed >> 48;    // 线性映射：bit 48..63
```

---

## 六、复现资料

| 内容 | 位置 |
|---|---|
| 完整技术日志（46 节，按时间） | `GHOSTLOCK_HANDOFF.md` |
| KernelSnitch 移植与验证 | `SNITCH_RESULT.md` |
| bootloader 静态分析 | `FASTBOOT_ANALYSIS.md` |
| 探针源码与二进制 | `probe/`（`gl_s10.c` 是主探针） |
| 内核镜像与符号表 | `firmware_analysis/kernel.raw`、`kernel.2023.syms.txt` |
| 内核源码树 | `SEA_AL00_02_HM_opensource/kernel/`（102）、`harmony3_src/`（103） |
| 固件包 | `*.zip`（102 组合、零售全量、9.1.1） |
| 反推/分析脚本 | `tools/` |

---

## 七、给后来者的三句话

1. **先确认这台机器的 `config.gz`**（`/proc/config.gz` 可读！）。所有结论都建立在
   逐条核对 config 上，凭印象必错。
2. **别信"存活 vs 崩溃"当判据**。要先有一个能解释的崩溃地址和精确偏移。
3. **先查 `/proc/kcore` 和 `perf_event_paranoid`**。这两个决定了整件事是否可能——
   本机两者皆无，所以不可行；换一台机器，结论可能完全不同。
