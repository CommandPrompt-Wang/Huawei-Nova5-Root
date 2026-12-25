# 借助HiSuite Proxy与Kirin-Tools，实现华为麒麟设备系统降级、无解锁码解锁BL并刷入GSI安卓镜像

> 本文件是文章的离线可读版本，已移除网页框架；图片保存在 `../images/zhihu-hisuiteproxy-kirin-tools/`。HTML 存档见 `../html/zhihu-hisuiteproxy-kirin-tools.html`。
>
> 来源：<https://zhuanlan.zhihu.com/p/2093827976853041468>  
> 作者：flanto  
> 日期：2026-10-14  
> 归档日期：2026-12-26（知乎专栏文章）

即使没有BL解锁码，只要可以进入COM 1.0模式，Kirin-Tools也可以解锁华为麒麟设备的bootloader（借助XLOADER等），但重启之后，较新版本的手机系统（如EMUI 10.0.0.188）可能会将BL重新回锁，因此使用Kirin-Tools解锁bootloader的同时刷回旧版本系统（如EMUI 9.1），就可以保持华为麒麟设备的BL解锁状态，这是刷入并运行GSI安卓镜像的基础条件。

以上操作需要用到的软件包括[HiSuite Proxy](https://github.com/ProfessorJTJ/HISuite-Proxy/releases)、与HiSuite Proxy版本对应的特殊版本的华为手机助手（如与HiSuite Proxy V3.1.3对应的[HiSuite 11.0.0.650_OVE](https://github.com/ProfessorJTJ/HISuite-Proxy/releases/download/3.1.3/HiSuite_11.0.0.650_OVE.rar)版本）、以及[Kirin-Tools](https://kirintool.cfd/)，这些软件均可以免费下载，其中[Kirin-Tools的源码还是可见的](https://github.com/kethily-daniel/Kirin-Tool)（但不是自由软件，因为禁止修改与再分发源码）。

由于华为手机助手目前已经无法实现降级到任意的系统版本，比如仅支持从HarmonyOS 2.0降级到EMUI 10、而不支持从EMUI 10降级到EMUI9，所以需要借助HiSuite Proxy，为华为手机助手（HiSuite）设置固件下载的代理（Proxy）地址（默认为127.0.0.1:7777），以“欺骗”HiSuite，使其将旧版本系统误认为是新版本系统，这样才能通过华为手机助手的“系统更新”功能，下载旧版本的系统固件。

HiSuite Proxy本身只能为HiSuite设置固件下载的代理地址，而需要下载的具体固件版本则需在网站 [Huawei Firm Finder v2](https://professorjtj.github.io/v2/) 中指定。安装特定版本的HiSuite（如11.0.0.650_OVE）之后，启动HiSuite Proxy V3.exe，勾选CUST PKG与Preload PKG复选框（CUST应该是Custom的缩写），再点击SETUP按钮，此时HiSuite Proxy会跳出一个黑底绿字的SetUP状态窗口，等待其提示Checks Finished, You can proceed to installation now，即可启动华为手机助手（HiSuite）并通过USB连接华为手机，做好系统升级的准备。

![HiSuite Proxy配置界面](../images/zhihu-hisuiteproxy-kirin-tools/01.jpg)

*HiSuite Proxy配置界面*

此时，在电脑浏览器中打开网址 [Huawei Firm Finder v2](https://professorjtj.github.io/v2/) ，其中有2点需要特别注意：

① 一定要是v2地址，否则的话，在非v2地址的 http://professorjtj.github.io 网页内点击Add ROM，实测网页左下角会提示Couldn't add the ROM (Get HiSuite Proxy)，尽管HiSuite Proxy已经正常运行；而且，HiSuite Proxy会同时在后面跳出一个错误提示窗口These roms aren't supported in the current version of Hisuite Downgrade to older verions is required，尽管已安装的HiSuite_11.0.0.650_OVE就是HiSuite Proxy V3.1.3推荐的HiSuite版本（在HiSuite Proxy V3窗口内点击Get HiSuite就会跳转到HiSuite_11.0.0.650_OVE的下载页面）。

![在非v2地址的professorjtj.github.io网页内Add ROM出现的错误提示](../images/zhihu-hisuiteproxy-kirin-tools/02.jpg)

*在非v2地址的professorjtj.github.io网页内Add ROM出现的错误提示*

![在非v2地址的professorjtj.github.io网页内Add ROM之后，HiSuite Proxy跳出的错误提示窗口](../images/zhihu-hisuiteproxy-kirin-tools/03.jpg)

*在非v2地址的professorjtj.github.io网页内Add ROM之后，HiSuite Proxy跳出的错误提示窗口*

② 不要点击任何广告！建议已出现ROM列表、但还未完全加载时，就手动按Esc键停止网页加载，以避免网址被广告劫持。千万不要被一些带有二维码、或伪装成验证码的广告所迷惑，同时要仔细辨认嵌入页面的广告的关闭按钮。页面即使已经正常加载，也可能随时被广告完全劫持（浏览器的返回按钮都无效），此时必须在浏览器地址栏重新粘贴<https://professorjtj.github.io/v2/>地址并手动加载，多试几次，必要时可以换个浏览器。

网页上方的4个输入框是ROM筛选条件，其中Phone Model指手机型号，这可以在手机的“设置”-“关于手机”中查看，如Mate 10 Pro为BLA-AL00；Region填C00表示中国（参考<https://www.bilibili.com/video/BV1Y3411c776>）；Target Version指需要下载的固件版本，其开头的数字一般代表EMUI大版本号。输入合适的手机型号与地区代码之后，找到合适的EMUI大版本号下的ROM条目，先后点击View ROM与Add ROM，如果网页左下角提示ROM succcessfully added，则说明ROM添加成功。

![成功Add ROM后的页面状态示例（注意左下角的ROM successfully added提示）](../images/zhihu-hisuiteproxy-kirin-tools/04.jpg)

*成功Add ROM后的页面状态示例（注意左下角的ROM successfully added提示）*

此时，可以进入已连接手机的华为手机助手，点击“系统更新”按钮，检查是否有已选择的ROM版本的系统更新。如果仍然提示“已是最新正式版”，同时HiSuite Proxy在后面跳出一个错误窗口，提示Group version not matched之类，说明选择的ROM版本与当前手机的系统版本不匹配，此时建议对合适的EMUI大版本号下的ROM条目一个个试错。比如，实测Mate 10 Pro在EMUI10的10.0.0.188(C00E186R1P5)系统版本下，如果要降级至EMUI9，仅能选择9.1.0.339(C00E320R1P1)，而任何其他的9.1版本都会报错。

![华为手机助手的“系统更新”界面](../images/zhihu-hisuiteproxy-kirin-tools/05.jpg)

*华为手机助手的“系统更新”界面*

华为手机助手“系统更新”功能不仅可以下载系统固件，默认也会在下载之后直接将固件刷入手机，如果仅打算降级系统而不解锁BL，完成这一步就已大功告成。但是，在下载完成并进入升级步骤之后，华为手机助手可能提示“升级失败”，比如10.0.0.188系统版本的Mate 10 Pro，使用11.0.0.650_OVE版本的华为手机助手降级至9.1.0.339，就会提示升级失败。此时，只能在Kirin-Tools内指定已通过华为手机助手下载的固件文件路径，之后借助Kirin-Tools线刷。如果要进一步解锁BL，就需要拆机，在短接触点的同时通过USB连接Windows电脑，进入华为麒麟设备的COM 1.0模式，再借助Kirin-Tools解锁Fastboot，无需BL解锁码。

不同的华为设备进入COM 1.0模式所需要短接的触点不同，具体可以自行搜索或购买短接图。比如，Mate 10 Pro将屏幕排线插座与电池排线插座之间的触点接地，同时通过USB连接电脑，就可以进入COM 1.0模式（参考 [机轩手机维修-华为mate10Pro（BLA-AL00）解账户锁，拆机短接进1.0](https://www.rootbbs.com/?id=103) ）。

![华为Mate 10 Pro进入COM 1.0模式需要将箭头中的触点接地（比如接右边的金属屏蔽罩）](../images/zhihu-hisuiteproxy-kirin-tools/06.jpg)

*华为Mate 10 Pro进入COM 1.0模式需要将箭头中的触点接地（比如接右边的金属屏蔽罩）*

如果设备管理器只出现一个USB SER未知设备，说明尽管手机已进入COM 1.0模式，但Windows没有为此设备安装驱动，此时可以在网上搜索下载华为COM 1.0驱动，之后在设备管理器双击USB SER未知设备，依次选择“更新驱动程序”-“从电脑中选择驱动程序文件”-指定已解压的COM 1.0驱动程序路径-在该路径中搜索安装驱动程序。驱动安装完成后，设备管理器中会出现一个HUAWEI USB COM 1.0设备，此时就可以使用Kirin-Tools解锁Fastboot，并线刷固件。

![华为COM 1.0端口成功连接并安装驱动后的设备管理器界面](../images/zhihu-hisuiteproxy-kirin-tools/07.jpg)

*华为COM 1.0端口成功连接并安装驱动后的设备管理器界面*

注意，在COM 1.0模式下，Kirin-Tools的Device Information - Read info是读不出设备信息的，这可能是因为COM 1.0模式本身并不带有Fastbot协议，而Kirin-Tools使用Fastboot协议读取设备信息。只有点击Unlock Fastboot，待Kirin-Tools将已解锁的Fastboot文件上传至设备之后，COM 1.0模式才支持Fastboot协议。

确保设备管理器中已有HUAWEI USB COM 1.0设备之后，启动Kirin-Tools，在左上角的下拉菜单选择自己设备对应的海思麒麟SoC型号（如Mate 10 Pro选择Kirin970），之后进入VCOM Operations - Unlock Fastboot界面，点击Unlock按钮，等待进度条完成。如果进度条卡住，或者报错Device does not respond，可以重新点击Unlock、重新打开Kirin-Tools、重新连接手机COM 1.0、或重启电脑再尝试。

![连接COM 1.0之后，使用Kirin-Tools解锁Fastboot的操作方法](../images/zhihu-hisuiteproxy-kirin-tools/08.jpg)

*连接COM 1.0之后，使用Kirin-Tools解锁Fastboot的操作方法*

成功解锁Fastboot之后，点击Device Information - Read info按钮，会看到Fastboot Lock和User Lock都是UNLOCKED状态。下一步，就可以刷入旧版本固件，以保持Fastboot解锁状态。

![使用Kirin-Tools成功解锁Faastboot后的Device Information状态示例](../images/zhihu-hisuiteproxy-kirin-tools/09.jpg)

*使用Kirin-Tools成功解锁Faastboot后的Device Information状态示例*

华为手机助手下载的固件ROM文件默认保存在C:\Users\用户名\Documents\HiSuite\ROM\目录，其中有3个文件夹，名称应与之前在<https://professorjtj.github.io/v2/>网址内点击View ROM所显示的文件名称基本对应，但小版本号可能不完全一样。

![华为手机助手下载的固件文件名与先前在网页中选择的固件名称对比（示例）](../images/zhihu-hisuiteproxy-kirin-tools/10.jpg)

*华为手机助手下载的固件文件名与先前在网页中选择的固件名称对比（示例）*

将这3个文件夹内的zip压缩包全部解压，确保每个zip解压出的文件都包含PTABLE.APP与UPDATE.APP。之后，启动Kirin-Tools，进入Flash Operations - Full OTA Flash界面，依次点击4个Browse按钮，指定之前解压出来的PTABLE.APP与UPDATE.APP文件路径，再点击Start按钮，等待刷写完成。

![使用Kirin-Tools刷入华为官方固件的操作界面](../images/zhihu-hisuiteproxy-kirin-tools/11.jpg)

*使用Kirin-Tools刷入华为官方固件的操作界面*

解锁Fastboot、接着Full OTA Flash刷写成功之后，直接重启可能是无法进入系统的（比如可能无限重启），这就需要在启动时进入eRecovery界面（比如启动时长按音量上键），选择恢复出厂设置，再重启才能正常启动。实测Mate 10 Pro在EMUI10的10.0.0.188(C00E186R1P5)系统版本下，可以使用Kirin-Tools解锁Fastboot、并在此之后使用Kirin-Tools刷入EMUI9的9.1.0.339(C00E320R1P1)版本固件，而且Fastboot的Unlocked状态可以一直保持。

实测华为Mate 10 Pro（麒麟970）通过以上方式解锁BL、并降级到EMUI 9.1后，可以刷写运行LineageOS 18.1（安卓11）的GSI镜像。GSI镜像下载地址可见 <https://github.com/Notproginfinix/phhusson-treble_experimentations/blob/master/Generic-System-Image-(GSI)-list.md> 。

我参考<https://www.bilibili.com/video/BV1we411H7xU>之中的用户评论，并在手机上安装了Treble Info应用查看GSI支持状态之后，猜测EMUI 9.1（安卓9）下的Mate 10 Pro应该可以运行system-as-root的安卓11 GSI镜像，于是从 <https://sourceforge.net/projects/andyyan-gsi/files/lineage-18.x/> 下载了lineage-18.1-20240121-UNOFFICIAL-arm64_bvS.img.xz，解压后使用fastboot flash system lineage-18.1-20240121-UNOFFICIAL-arm64_bvS.img命令刷入GSI镜像。注意，仅需要刷写system分区，其他分区不用动。

刷写成功后，重启时按音量上键进入eRecovery界面，选择恢复出厂设置，等待手机重启进入恢复出厂设置状态，之后再擦写Cache，完成后重启，即可正常进入LineageOS 18.1。

![华为Mate 10 Pro解锁BL后的Fastboot界面、以及刷入的GSI镜像LineageOS 18.1截图](../images/zhihu-hisuiteproxy-kirin-tools/12.jpg)

*华为Mate 10 Pro解锁BL后的Fastboot界面、以及刷入的GSI镜像LineageOS 18.1截图*

以上刷写GSI镜像的操作并不需要安装TWRP，且提供恢复出厂设置功能的固件保存在ramdisk_recovery分区内（这不同于eRecovery），所以如果要将第三方REC刷入ramdisk_recovery分区，建议首先使用Kirin-Tools在COM 1.0下备份原厂的ramdisk_recovery分区（大小为32M），以避免第三方REC无法正常运行，导致设备无法恢复出厂设置。比如，Mate 10 Pro在EMUI 9.1下，将官方TWRP（twrp-3.2.1-0-blanc.img）刷入ramdisk_recovery分区后，TWRP仅能运行几秒钟，手机就自动重启进入了Fastboot模式，原因不明，这就导致恢复出厂设置无法实现，此时使用fastboot将之前备份的原厂ramdisk_recovery分区镜像重新刷入后，才能正常进行恢复出厂设置。
