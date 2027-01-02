# 未来（可能）的工作（2027-01-01）

这里是未来可能开展的工作清单（不是已承诺的执行计划）。原则仍是先做不接触设备的离线工作；零售机保持现状，工程机在离线准备完成并确认风险可控之前不做写入类操作。

## 背景

- **零售机**：SEA-AL00，HarmonyOS 2.0.291，内核 4.14.116。临时 root 与 SukiSU-Nova late-load 已稳定；Xposed 因 system_server 运行于 Maple runtime 而无法注入（见 [08](08-selinux-policy-edit.md)、[09](09-vector-adaptation.md)）。
- **工程机**：EMUI 9.1.1.110(C00E130R1P5log)，内核 4.9.154（2020-02-20 编译），`bootlock=unlocked`（FBLOCK=0）、`userlock=locked`，SELinux Enforcing，adb shell 为 root（adbd 运行于 `u:r:su:s0`，系统没有 `su` 二进制）。系统是 9.1 系统加 `eng_system` overlay 的 14 处 bind mount（adbd、SELinux 策略、`prop.default`、`/eng`）；启动参数为 `androidboot.verifiedbootstate=orange`。
- **loader 对比**（[附录 2027-01-01](appendix/2027-01-01-kirin-loader-unlock-analysis.md)）：710 有原厂 `usr_fastboot_unlock`，其 `isec_userlock_check` 被改为 `mov w0,#0; ret`；970 同函数未改；810 的 fastboot（EMUI 10.1.0，`Chipset-orlando10.1.0.(0HFD)_FASTBOOT`）无解锁处理器，也没有 `oeminfo_lock_stat`、`userlock_hmac` 等字符串。工程机 stock fastboot 的版本串是 `Chipset-orlando9.1.1.(05BN)_FASTBOOT`（密文，未分析），两者不是同一版本。
- 710 的 `oeminfo_lock_stat_write`（0x1c028fe8，0x228 字节）写 oeminfo item `0x5d`：参数 1 写 `HMAC("ABABCDCDEF")`，参数 2 写 `HMAC("EFEFABCDEF")`，即 USER Lock 的存放形式。
- 9.1.1.110 stock fastboot 只有 `oem lock-state info` 等少数命令；`oem unlock`、`oem hwdog ...` 返回 `invalid command`。
- 公开资源：[KernelSU_on_Huawei](https://github.com/xixiaobei-bei/KernelSU_on_Huawei) 的 `SEA-AL00-TL00_EMUI9.1_RKSU.img`（4.9.154，内置 KernelSU）；HwFans 镜像的官方 EMUI 9.1.1 内核源码。
- **810 xloader 已解出明文**（记号 **10c**；Kirin-Tool `xloader.ktl`，163,840 字节，另有 `uce.ktl` 53,248 字节；文件在工作区 `tools\work\kt_dec\hisi810_xloader.bin`、`hisi810_uce.bin`）：内含 `XLOADER!`、`xloader`、`hisee_img`、`hisee_fs`、`fastboot`、`Flash Boot mode to read fastboot!`、`ImgDlVerify fail!`、`sec verify err/succ`、efuse 相关字符串；没有 `AES`/AES S-box、`smc`、`trustfirmware`/`teeos` 字样。启动链为 BootROM → xloader（明文）→ 后续阶段，依赖是线性的，不存在"相互加密"的环。**注意**：该套件配套 fastboot 为 EMUI 10.1.0（`Chipset-orlando10.1.0.(0HFD)`），不是本机 9.1.1.110 stock（`Chipset-orlando9.1.1.(05BN)`），代码级结论只对 10c 成立（见附录 §3.16；命名约定见附录 §3 开头：10c=社区 10.x、910=本机密文、910i=本机 inSE 变体、9185=9.1.1.185 包内、h2=2.0.291 包内）。
- **ROM 侧接口**：`/vendor/lib64/libBootloaderOeminfo.so` 导出 `check_Bootloader_Lock()` / `operate_Bootloader_Lock(bool)`，读写 oeminfo item `0x5f` 的 bit0；唯一调用方是防盗窃 HAL `vendor.huawei.hardware.huaweiantitheft@1.0-impl.so`（`IHuaweiAntiTheft::checkBootloaderLock/operateBootloaderLock`）。`/vendor/bin/oeminfo_nvm_server` + `liboeminfo.so`（`/dev/socket/oeminfo_nvm`，按进程做权限检查）可读写 oeminfo item。
- **USER Lock 值的来源**：710 的 `userlock_hmac` 调用 secboot 的 `derive_seckey`（tag `USER`）在安全世界派生密钥，再对 `"ABABCDCDEF"` 做 HMAC 写入 oeminfo `0x5d`；Android 侧未发现该派生接口（`libhisec.so`、`libteec*`、`hisecd` 中无 userlock/derive 字符串）。
- **TEE 客户端栈**：9.1 ROM 运行 `vendor.huawei.hardware.libteec@2.0::ILibteecGlobal` HIDL 服务，提供 `openSession` / `invokeCommand` / `closeSession`（带 `CheckInputPidUidEij` 权限检查）；`/vendor/bin/*.sec` 有 19 个 UUID TA 包，多数能在 ROM 中找到对应客户端（keymaster、指纹、人脸、钱包、防盗等），未发现 secboot/fastboot 解密相关客户端。
- **内核与内存**：9.1 内核 4.9.154 的 Mali kbase 为 `r16p0-00cet5`，在 CVE-2023-6241 影响范围（Bifrost r11p0–r25p0）内；设备无 `/dev/mem`、无 `/proc/kcore`；`/proc/iomem` 中 `0x19000000-0x1fffffff` 为 System RAM（包含 fastboot 装载地址 `0x1C000000`）；当时 uptime 约 5375 秒。

## 硬约束（本轮不做）

- **不拆机**。COM1.0（BootROM 串口下载模式）需要断开电池、短接测试点并使用工程线（见 [03](03-com10-rescue.md)）。因此经 COM1.0 加载 patched fastboot 解锁 USER Lock、以及 bootloader 级损坏后的恢复，本轮不可用。
- 不向 `fastboot`、xloader、`vbmeta`、`vrl`、ptable、`system`/`vendor` 等分区写入镜像。工程机上如做设备实验，只允许可逆的 `kernel` 分区操作。
- 不改变零售机状态。

## 1. 离线工作（先做，无设备写入）

### 1.1 810 xloader 反汇编与解锁函数比对（已完成大半）

- 反汇编 10c（社区 10.x 明文）：定位 `sec verify`、`ImgDlVerify` 的实现与后端（TEE/SMC、efuse 或本地），确认 xloader 是否调用安全世界服务，以及 fastboot 的校验/解密路径与密钥来源。纯离线。
- 用 710 `oeminfo_lock_stat_write` 的代码特征对 810 fastboot 做函数级匹配，确认 810 是确实没有该函数，还是只是字符串被剥离。
- 注意：现有的 810 明文 fastboot 是 EMUI 10.1.0 版本，按公开说法该版本已移除 `oeminfo_lock_stat_write`，匹配预计为阴性；要判断 9.1.1.110 stock fastboot 是否有该函数，需要一份 9.1 代明文 fastboot（目前没有），或从其它 810/9.1 loader 包、工厂包中寻找。
- 检查 810 锁状态权限函数（0x1c01a398）引用的状态位与 oeminfo 读写路径，确认是否存在其它写 USER Lock 的入口。
- 结论补入 [04](04-bootloader-unlock.md) 与附录。

### 1.2 9.1.1.110 内核源码与基线内核

- 取 HwFans 的 `SEA_AL00_TL00_PIE_EMUI9.1.1_opensource`（华为官网发布的 EMUI 9.1.1 内核源码），确认版本为 4.9.154 并核对编译配置。
- 构建 stock 内核，与工程机 dump 的 `eng91_kernel.bin` 对照（版本串、配置、体积），确认可复现。
- 产出：可刷入的 4.9.154 stock kernel 镜像（`ANDROID!` v0 头、`ramdisk_size=0`、`page=0x800`、gzip 载荷）。
- **结果（2027-01-02）**：编得出但刷不进。WSL + `merge_orlando_defconfig`（内核自带 defconfig，`GCC_PLUGIN_*`/`HUAWEI_CFI`/`MODULE_SIG`/`CONTEXTHUB_SHELL` 等为关，避开缺插件/缺源码）+ LineageOS GCC 4.9 编出 vmlinux/Image.gz（vermagic `4.9.154 SMP preempt mod_unload modversions aarch64` 与设备一致）；但 `fastboot flash kernel` 只接受华为签名的包格式镜像（4KB 安全头 + `ANDROID!` + AVB0/AVBf），自编镜像 `image verification error`。注意：源码包必须在 Linux/ext4 解压（NTFS 吞掉 12 组仅大小写不同的文件）；用设备 `/proc/config.gz` 直接编会撞缺插件/缺源码。

### 1.3 SukiSU / RKSU 内核

- 方案 A（对照）：KernelSU_on_Huawei 的 `SEA-AL00-TL00_EMUI9.1_RKSU.img`，已核对为 4.9.154 + 内置 KernelSU。
- 方案 B（自编）：官方 9.1.1 源码 + SukiSU-Nova（non-GKI 集成）构建 4.9.154 内核，并准备对应管理器。
- 记录两者 SHA256、版本串与配置差异。
- **结果（2027-01-02）**：判定不可行。`SEA-AL00-TL00_EMUI9.1_RKSU.img`（含 KernelSU ×224）核对无误，但 `fastboot flash kernel` 被签名校验拒（`image verification error`）；从 Android root `dd` 写入 → bootloader 启动失败（panic/WDT→fastboot）。没有华为私钥，内置内核装不上。

### 1.4 用于验证引导链校验的测试镜像

- 由 stock 内核镜像出发，只修改一个无害的版本串（不改变功能），重打包为测试 kernel。
- 记录改动点与 SHA256，供后续判断引导链是否校验未签名的 boot 镜像。
- **结果（2027-01-02）**：无需再构造测试镜像——`dd` 实验已给出答案：bootloader 校验**镜像自带的华为签名**，不绑 vbmeta digest。证据：9.1.1.185 包 KERNEL（不同 build 的签名镜像）fastboot 刷入后正常启动；未签名内核 dd 后无法启动；.110 原厂内核 dd 回去能启动。

### 1.5 回滚与判定

- 备份：`91eng\eng91_kernel.bin`（25,165,824 字节）；`91eng\` 下另有工程机全套分区 dump。
- 恢复：`fastboot flash kernel <eng91_kernel.bin>`（工程机 FBLOCK=0；810 board fastboot 的权限白名单包含 `flash:kernel`，但 9.1.1.110 stock fastboot 是否允许尚未验证，设备测试前先确认）；需要时用音量键组合进入 fastboot。
- 判定：
  - 测试内核能启动 → FBLOCK 解锁已足够，引导链不校验未签名 boot 镜像 → 进入 1.3 的内核测试。
  - 不能启动 → USER Lock 的引导校验生效；解锁 USER Lock 需要 COM1.0（拆机）或 9.1 代 810 明文 fastboot（目前没有）→ 暂停，先恢复设备。
- 前置确认：设备测试前读取 `oem lock-state info` 与 `ro.boot.*`，记录状态。
- **结果（2027-01-02）**：备份与恢复流程已实测。`91eng\kernel_backup_20270102.bin`（25,165,824 B，MD5 `3f16ff37…892cd080` = `eng91_kernel.bin`）；恢复路径 = `fastboot flash kernel <对应版本更新包的 KERNEL>`（签名包格式）或"另一内核上用 JITBreak 拿 root 后 `dd` 回原厂内核"（185→110 流程已验证两次）。

### 1.6 ROM 侧接口排查（优先：libBootloaderOeminfo / oeminfo 0x5f）

- **优先**：`/vendor/lib64/libBootloaderOeminfo.so` 的 `check_Bootloader_Lock()` / `operate_Bootloader_Lock(bool)`（读写 oeminfo `0x5f` 的 bit0），唯一调用方是防盗窃 HAL `vendor.huawei.hardware.huaweiantitheft@1.0-impl.so`（`IHuaweiAntiTheft::checkBootloaderLock/operateBootloaderLock`）。先做：确认该 HIDL 服务是否注册（`lshal`）与是否可调用；写一个只读的本地调用（或经 HAL）执行 `check_Bootloader_Lock()`，读出 `0x5f` 当前值；再评估该 bit 在引导链中的语义（是否为第二个 bootloader 锁标志 / 反盗窃锁）。
- 若只读确认该 bit 有意义，再设计可逆实验：先备份 oeminfo，调用 `operate_Bootloader_Lock(false)`（或等价写 `0x5f`），重启观察 `oem lock-state info` 与能否启动；无论结果如何，保留原值与回写方案。
- 枚举 `/vendor/bin/*.sec` 的 TA 与 ROM 中对应客户端（UUID → 客户端库），确认是否存在与 secboot/fastboot 解密相关的 TA；记录 `ILibteecGlobal` 的权限清单（`CheckInputPidUidEij` 依赖的配置）。
- 列出 9.1 工程 ROM 的暴露面：`/eng` 内容、`lshal` / `service list` 中的 HIDL/binder 服务、`oeminfo_gamma` 等测试工具，寻找除 `operate_Bootloader_Lock` 外能写 oeminfo / 锁状态或与 bootloader 交互的接口。
- 用 `liboeminfo` 全量列出 oeminfo item（名称/id/长度/值），寻找与锁相关但尚未注意的项；记录 `0x5d` 的实际内容（不伪造）。
- 如果 Android 侧找不到可用的 TEE 接口，将结论记为"TEE oracle 仅 bootloader 可见"，转 1.7。

### 1.7 物理内存残留（需内核 R/W）

- 用 9.1 内核 4.9.154 + Mali r16p0 的 CVE-2023-6241 路径（影响范围 r11p0–r25p0）评估移植 2.0.291 的 exploit，目标为内核 R/W。
- 拿到内核 R/W 后扫描物理内存中启动时解密出来的 fastboot 明文残留（重点区间 `0x19000000-0x1fffffff`，即 `0x1C000000` 的 fastboot 装载地址所在）；注意 uptime 越久越可能被复用，需重启后立即扫描，并先确认该区间是否被内核保留。
- 同时检查 `pstore`、`bootfail_info`、`dfx` 等是否留有 bootloader 阶段的内存/日志。
- **结果（2027-01-02）**：JITBreak 9.1 完整走通（物理 R/W、cred/root、SELinux bypass、add_key，设备实测；详见 [appendix/2027-01-02-emui91-jitbreak-validation.md](appendix/2027-01-02-emui91-jitbreak-validation.md)）。RAM 扫描低位大部分 + 高位 4.5GB 全部：**无 fastboot 明文**（`ANDROID!` 为 OTA 元数据、成组命中为 cmdline 副本/exploit needle 自命中）；`bootfail_info` 仅旧 crash 记录。教训：不要扫 `0xe0000000–0x100000000`（外设/保留区，曾致设备失联）。KernelSU 三条路线（LKM/内置内核/hkip debugfs）均判定不可行。

### 1.8 9.1 stock fastboot 黑盒命令探测

- 9.1.1.110 stock fastboot 是密文，按黑盒方式探测命令面：用 710/810 白名单里的 oem 子命令逐个试（`oem oeminforead`、`oem get-bootinfo`、`oem frp-erase`、`oem poweronlock_unlock`、`oem check-image`、`oem getencryptsn`、`oem check-rootinfo` 等），记录可用命令与返回信息。
- 只发送查询/信息类命令，不写分区；如发现可读 oeminfo/锁状态的命令，记录结果并与 1.6 的 oeminfo 清单对照。
- **结果（2027-01-02）**：进入方式为 `adb reboot bootloader`（9.1 无动态分区、无 fastbootd，`adb reboot fastboot` 只是普通重启）。可用只读命令：`oem lock-state info / get-bootinfo / check-rootinfo / get-build-number / get-sn / get-product-model / get_key_version / get_poweronlock_info(=unlock) / get_socid / get_sub_socid / get_flash_count / get_nv_count / battery_present_check / getencryptsn / check-image(=verify fail)`；`oem oeminforead` 需 `<oem_nv_item>-<n>` 语法，970 的 item 表不被 9.1 认。`flash` 命令通但只认华为签名包格式。

## 2. 设备实验（离线准备完成后，需确认）

1. `adb reboot bootloader`，确认 FB unlocked / USER locked；
2. 刷入 1.4 的测试内核 → 重启 → 观察是否进入系统；
3. 成功则刷入 1.3 的内核 → 安装管理器（RKSU 对应 KernelSU v3.0.0-30-legacy 管理器；SukiSU-Nova 对应其发布）→ 验证 `su` 与模块；
4. 失败则立即回刷 `eng91_kernel.bin`；若无法进入 fastboot，只能拆机走 COM1.0（本轮不做）。

**实际执行（2027-01-02，工程机）**：演变为"dd 实验"。备份 kernel 分区后：`fastboot flash kernel` 自编/RKSU 镜像均被签名校验拒；`fastboot flash kernel <9.1.1.185 包 KERNEL>` OKAY 且能启动（user 内核，eng layer 暂失）；用 JITBreak（.185 偏移）从 shell 拿 root `dd` 回 .110 eng 内核恢复（两次验证）。`dd` 未签名 RKSU 内核 → 启动失败进 fastboot，同流程恢复。结论：换内核只能用华为签名的包格式镜像；日常 root 用 JITBreak（每次开机运行，in-process su daemon）。

## 3. 另一条线：Maple 与 Xposed 适配（零售机 2.0.291）——已放弃（2027-01-02 用户决定）

- 复现 LSPosed/Vector 在 system_server 的失败现场，确认 system_server 的 Maple 加载路径（mygote、`libmaplecore-all.so`、`libandroidmpl-rt.so`）。
- 在 Maple 运行时中寻找 ArtMethod/entrypoint 的等价结构或可注入点，替换 LSPlant 对 ART 的假设。
- 评估 Maple 下在线 dex 加载（`InMemoryDexClassLoader` 返回 cookie=null）的替代路径。
- 产出：可复现的最小用例与结论，补入 [08](08-selinux-policy-edit.md)、[09](09-vector-adaptation.md)。

## 4. 状态

- [x] 1.1 810 xloader 反汇编与解锁函数比对（剩余：910i/910 侧、`0xcff22000` 命令语义）
- [x] 1.2 9.1.1.110 内核源码与基线内核（编得出；刷入被华为签名校验拦）
- [x] 1.3 SukiSU / RKSU 内核镜像（判定不可行：无华为私钥）
- [x] 1.4 引导链校验测试镜像（结论：校验镜像自带签名，不绑 vbmeta digest）
- [x] 1.5 回滚与判定（备份 + 185→110 dd 恢复流程验证）
- [x] 1.6 ROM 侧接口排查（libBootloaderOeminfo / oeminfo 0x5f 优先）（0x5f 缺失；TA 全映射无 secboot/fastboot 相关；oeminfo 目录表解析；结论：ROM 侧无杠杆，且 bootloader HMAC 挡写）
- [x] 1.7 物理内存残留（内核 R/W）（JITBreak 走通；无 fastboot 明文；KernelSU 不可行）
- [x] 1.8 9.1 stock fastboot 黑盒探测（命令面已记录）
- [x] 2 设备实验（结论：自编/未签名内核不可装；JITBreak 为可用 root 方案）
- [x] 3 Maple 适配（暂时决定放弃）

## 5. 进展

- 2027-01-01：完成只读侦察（未重启、未写分区），记录见 [appendix/2027-01-01-eng91-readonly-recon.md](appendix/2027-01-01-eng91-readonly-recon.md)。
  - 1.6 部分：确认防盗 HIDL 服务存在；root 下调用 `check_Bootloader_Lock()` 返回 0，但 logcat 显示 oeminfo item 0x5f（95）不存在，`check` 的 0 是读取失败后的默认值，不是有效锁状态；TA 与客户端枚举完成一部分，未见 secboot/fastboot 解密相关的 TA。
- 2027-01-02：JITBreak 9.1 设备验证走通；KernelSU 三条路线（LKM / 内置内核 / hkip debugfs）判定不可行；fastboot 命令面探测、RAM 扫描（无 fastboot 明文）、bootloader 日志分析（hwdog_certify 锁状态来自 HMAC 保护的 oeminfo）、970 明文 fastboot 的 hwdog_certify TLV 解析开场。记录见 [appendix/2027-01-02-emui91-jitbreak-validation.md](appendix/2027-01-02-emui91-jitbreak-validation.md)。
  - 1.6 补完：TA→客户端全映射（无 secboot/fastboot 相关 TA）、/eng 与 lshal/service list 枚举（`oeminfo_gamma` 仅 LCD gamma 工具）、oeminfo item 目录表首遍解析（32B 记录，0xb240 起，48MB 处镜像副本；无 0x5f）。结论：ROM 侧无锁状态杠杆，且 bootloader HMAC 挡写 → 1.6 关闭。
  - Maple 适配线经用户决定放弃。
  - 1.1 部分：810 xloader / uce 已解出明文；xloader 为 Thumb-2（AArch32，0x22000，入口 0x23154），ELF 结构、分区表、`sec verify` 调用关系已理出（详见附录 §3.1–3.3、§3.6–3.13）。未发现 AES/SHA-256 常量、ARM 加密扩展指令或 SMC/HVC——xloader 本地不做对称解密；读 vrl/fastboot 分块后会调 `0x238bc` 向 `0xbdf30600` 写命令 `0xcff22000`（疑似交给 boot 阶段安全引擎/TEE 处理），其实体与命令语义、AES 算法/密钥来源、hisee/trustfirmware 角色仍待确认（离线可得材料里查不到这些常量）。
  - 1.1 追加（2027-01-01 晚）：公开资料（Hexacon 2022 HARA KIRIN）确认 810 的 xloader signed+encrypted、密钥只在 crypto engine、固件靠 device-as-oracle 取明文；`0xbdf30600` 邮箱同一份代码也出现在公开的 Kirin 810 BootROM dump（Zenofex/SoC-BootROMs）里 → 是 SEB/加密引擎接口（附录 §3.15）。
  - 1.1 追加（2027-01-01 晚）：只读 dump 本机裸 LUN `sda`（2 MiB）找到 xloader 原始区：`xloader`（密文；头与 9.1.1.185 包内 XLOADER 只差 294/4096 签名区，payload 同样 0x29000）+ `uce`（0x29000 处的记录组，头与 `uce.bin` 匹配）+ `xloader_inse`（**明文 ELF**，0x11000、e_entry 0x23154、build 2019-03-26，带 `hisee_boot`/`inse_*` 串；inSE = integrated Secure Element）。10.1.0 的明文 xloader 与 9.1 系列不同版（记录组 0x28000）。`xloader_inse` 是否本机正常启动所用未确认（附录 §3.17）。
