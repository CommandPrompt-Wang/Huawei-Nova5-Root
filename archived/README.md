# 参考资料与本机实验产物存档

本目录保存两类内容：

1. **文章类参考资料离线存档**（`html/`、`md/`、`images/`）——研究笔记中引用的文章的离线副本，以免原页面被删除或修改后无法查证。归档日期：2026-12-26。
2. **本机实验产物源码**（`route3/`、`zygprobe/`、`route1-rules-history/`）——研究过程中已完成使命或已搁置的实验源码，不参与构建，保留可查证。归档日期：2026-12-27。

## 文章类参考资料

### 存档方式

- `html/`：文章正文的 HTML 存档。已移除站点导航、侧栏、评论等页面框架，图片改为本地路径，离线打开即可阅读；不是整页原样快照。
- `md/`：由同一份正文转换的 Markdown 可读版本，图片同样使用本地文件。
- `images/`：各文章引用的图片，按文章分目录保存。

### 文章列表

| 文章 | 作者 / 日期 | 原始链接 | 存档 | 图片 |
|---|---|---|---|---|
| 借助HiSuite Proxy与Kirin-Tools，实现华为麒麟设备系统降级、无解锁码解锁BL并刷入GSI安卓镜像 | flanto / 2026-10-14 | <https://zhuanlan.zhihu.com/p/2093827976853041468> | [HTML](html/zhihu-hisuiteproxy-kirin-tools.html) · [Markdown](md/zhihu-hisuiteproxy-kirin-tools.md) | 12 |
| Test Point Break: Analysis of Huawei’s OTA Fix For BootROM Vulnerabilities | Lorant Szabo / 2021-08-19 | <https://labs.taszk.io/articles/post/huawei_kirin990_bootrom_patch/> | [HTML](html/taszk-kirin990-bootrom-patch.html) · [Markdown](md/taszk-kirin990-bootrom-patch.md) | 2 |
| 华为麒麟Kirin BootROM及USB下载模式深度解析 | Natsume324 / 2025-05-16 | <https://blog.natsume324.top/archives/kirin-bootrom-usb-download-mode> | [HTML](html/natsume-kirin-bootrom-usb-download-mode.html) · [Markdown](md/natsume-kirin-bootrom-usb-download-mode.md) | 8 |
| Gone in 5 Seconds: How WARN_ON Stole 10 Minutes | Tan Ze Jian / 2025-05-30 | <https://starlabs.sg/blog/2025/05-gone-in-5-seconds-how-warn_on-stole-10-minutes/> | [HTML](html/starlabs-dirty-pagetable.html) · [Markdown](md/starlabs-dirty-pagetable.md) | 2 |
| GHSL-2023-224: Freed GPU memory access in Arm Mali GPU driver - CVE-2023-6241 | GitHub Security Lab（Man Yue Mo）/ 2024-03-21 | <https://securitylab.github.com/advisories/GHSL-2023-224_Arm_Mali/> | [HTML](html/ghsl-2023-224-mali.html) · [Markdown](md/ghsl-2023-224-mali.md) | 0 |

### 说明

- 归档时通过浏览器打开原始页面，提取文章正文并下载正文引用的图片；正文中的外部链接保留原地址。
- 这些文章是 [notes/07-lessons-and-references.md](../notes/07-lessons-and-references.md) 中的参考资料；正文中的研究结论见 [notes/](../notes/README.md)。
- 如果原始页面失效，以上 HTML、Markdown 和 `images/` 中的图片仍可离线使用。

## 本机实验产物

### route3/ — sucompat 拦截 setenforce/getenforce（已验证，已搁置）

在 4.14 内核模块的 sucompat 中挂钩 `sys_call_table` 的 `read`/`write`，识别对 `/sys/fs/selinux/enforce` 的访问并用模块内模拟位应答，使 `setenforce 0/1`、`getenforce` 在 `CONFIG_SECURITY_SELINUX_DEVELOP` 未开启的内核上"可用"。已验证有效，但只是接口模拟，真实 SELinux 判定不变，收益有限，完成后搁置，未接入现有模块。

- `enforce_hijack.c/h` — 挂钩实现（接入 `core/init.c` 与 `Kbuild`）
- `patch.py` — 自动应用补丁的脚本
- 详细验证记录见 [../notes/08-selinux-policy-edit.md](../notes/08-selinux-policy-edit.md) 的"路线 3"一节

### zygprobe/ — Zygisk 注入探针（已完成使命）

最小 Zygisk 模块（Magisk Zygisk API + NDK 构建），在 `onLoad`/`preAppSpecialize`/`postAppSpecialize`/`preServerSpecialize`/`postServerSpecialize` 中写日志与属性，用于验证 Zygisk Next 在本机的注入链路。

实测结论（2026-12-26）：Zygisk Next 1.5.3-880 加载 64/32 位模块正常；app 进程（ART）回调全通；system_server（Maple runtime）的 `preServer`/`postServer` 回调也执行。该结论是后续 Xposed 框架兼容性判断的基础。

- `probe.cpp` — 探针实现
- `zygisk.hpp`、`api.hpp` — Zygisk API 头文件
- `module.prop` — 模块描述

### route1-rules-history/ — 路线 1 规则集开发中间版本

`rules_min.c`（单步验证 add_type）、`rules_min2.c`、`rules_probe.c`（探针版）是路线 1 调试过程中的中间规则集，用于定位 avtab 哈希与 prmem 只读问题；最终版本 `rules414.c` 已在 `root/kernel/patch-4.14/` 正式入库。中间版本的定位过程见 [../notes/appendix/2026-12-26-to-27-route1-selinux-work-log.md](../notes/appendix/2026-12-26-to-27-route1-selinux-work-log.md)。

### 说明

- 均为源码存档，**不参与构建**；签名模块、私钥一律不入库。
