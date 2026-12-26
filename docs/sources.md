# EasePi ARS2 与 RTD1296 资料索引及验证记录

2026-12-26 · 核对对象为 OpenWrt 21.02.3 r16974-17b7b13984 的 ARS2 4 GB 版本。已读取[原厂实机基线](hardware.md)并完成 [6.18.55 离线构建与验证](linux-6.18.md)，未刷写或在实机启动新内核。

## ARS2 板级源码

[固定提交](https://github.com/istoreos/istoreos/tree/17b7b13984454be9ccae46d7862af37504a3a98a) · [下载源码归档](https://codeload.github.com/istoreos/istoreos/tar.gz/17b7b13984) · [官方固件目录](https://fw.koolcenter.com/iStoreOS/ars2/) · [下载官方 SDK](https://fw.koolcenter.com/iStoreOS/ars2/openwrt-sdk-21.02.3-realtek-rtd129x_gcc-7.5.0_musl.Linux-x86_64.tar.xz) · [官方构建说明](https://doc.linkease.com/zh/guide/easepi-ars2/opensource.html)

| 文件 | 用途与边界 |
| --- | --- |
| [Linux 4.9 板级树](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/dts-4.9/ars2.dts) | 第 22–27 行明确删除两个盘位的供电 GPIO。MISC 11、12 是指示灯。第 72–83 行列出绿灯 97、红灯 98、风扇 15，均为高电平有效。实际供电电路仍需原理图或实测。 |
| [4 GB 内存定义](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/dts-4.9/rtd1296-4GB.dtsi) 与 [共享设置](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/dts-4.9/rtd1296-base.dtsi) | 查看高地址保留段、RBUS、固件池和 GPIO。跨内核移植时须结合运行时 FDT 和物理内存图。 |
| [关机控制](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/dts-4.9/rtd1296-pmic-off.dtsi) | 指定 G2227 关机。源码注释提示完全关断后需重新接通电源，实机待验。 |
| [U-Boot 设备树](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/dts-uboot/ars2.dts) | 引导阶段的灯、键和风扇配置。不可把其中的全局编号直接当成 Linux GPIO 控制器内偏移。 |
| [内核配置](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/rtd129x/config-4.9#L153-L158) | SDK 的 `.config` 与此处的三个网络选项一致。RTL_HW_L2_ONLY 启用，RTL_HW_NAPT、RTL_HARDWARE_NAT 关闭。原机加速能力需另验。 |
| [镜像定义](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/image/rtd129x.mk) 与 [打包过程](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/image/Makefile) | 核对 ARS2、8 GB eMMC、DDR 设置、内核和救援包各自来源。[布局文件](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/image/config/emmc_8gb.json) 仅供核对。 |
| [U-Boot 构建](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/package/boot/uboot-realtek/Makefile) 与 [Realtek 补丁](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/package/boot/uboot-realtek/patches/901-realtek.diff#L6904-L6980) | 2015.07，rtd1296_qa_NAS。补丁中 rtk_call_booti 调用 do_booti，并处理 FDT。仍需确认实机能否交互及加载外部 Image。 |

**缺口。** 源码归档含 fsbl.bin、音频固件等二进制，构建还引用预编译包。官方 SDK 含 4.9.282+ 的 .config、头文件、模块及构建工具，检查其 Linux drivers 子树未找到 C 源文件。没有证据表明仅靠这两项能从源码重建完整 BSP。

## 同芯片参考源码和图纸

- [Banana Pi 官方资料页](https://wiki.banana-pi.org/%E9%A6%99%E8%95%89%E6%B4%BE_BPI-W2) 和 [BPI-W2 BSP](https://github.com/BPI-SINOVOIP/BPI-W2-bsp)。Linux 4.9.119、U-Boot 2015.07、打包和构建工具。与 ARS2 版本有差异。
- [BPI Android 7 / OpenWrt](https://github.com/BPI-SINOVOIP/BPI-1296-Android7) 中的 [Realtek 网口时钟和初始化代码](https://github.com/BPI-SINOVOIP/BPI-1296-Android7/blob/d377aa6e73ed42f125603961da0f009604c0754e/Openwrt/linux-4.1.7/drivers/soc/realtek/rtd129x/hw_nat/AsicDriver/rtd129x_clk.c)。
- [BPI-W2 V1.1 原理图](https://drive.google.com/file/d/1Xn7-nlY0kVJacnRh_EpuS5Fw92_b6qqu/view?usp=sharing)，2019-06-14，15 页。仅可对照芯片引脚与 W2 接线。未发现可核验的 ARS2 原理图或 PCB 工程。
- [社区新版驱动](https://github.com/JalenLin/BPI-W2-linux)，参看 [双网口](https://github.com/JalenLin/BPI-W2-linux/blob/main/docs/second-ethernet.md) 和 [SATA](https://github.com/JalenLin/BPI-W2-linux/blob/main/docs/sata.md) 开发记录。

## 芯片资料

[Banana Pi 文档入口](https://wiki.banana-pi.org/%E9%A6%99%E8%95%89%E6%B4%BE_BPI-W2) · [六份寄存器草案 RAR](https://drive.google.com/file/d/1PLlU5d0INA2U6Er5unEC7-FpnAmkSh7x/view?usp=sharing)

RTD1296DB / DC / PB Datasheet 1.6 为 2017-01-26 版，共 92 页，涵盖引脚、电气参数、时钟、供电时序与功能简介。封面有开发伙伴保密标记，请向厂商确认使用权限。下面的 PDF 已逐份下载，与 RAR 内同名文件逐字节一致。文档采用 Kylin 等项目名，寄存器应按芯片修订版及 BSP 交叉验证。

| 文件直链 | 页数 | 重点 |
| --- | ---: | --- |
| [Kylin_MISC_ARCH_draft.pdf](https://download.banana-pi.dev/d/ca025d76afd448aabc63/files/?p=/Documents/BPI-W2/Kylin_MISC_ARCH_draft.pdf&dl=1) | 237 | GPIO、中断状态和屏蔽寄存器 |
| [Kylin_CardReader_spec_draft.pdf](https://download.banana-pi.dev/d/ca025d76afd448aabc63/files/?p=/Documents/BPI-W2/Kylin_CardReader_spec_draft.pdf&dl=1) | 68 | SD、SDIO、eMMC 封装寄存器与描述符 |
| [Kylin_SATA_Arch_draft.pdf](https://download.banana-pi.dev/d/ca025d76afd448aabc63/files/?p=/Documents/BPI-W2/Kylin_SATA_Arch_draft.pdf&dl=1) | 34 | SATA MAC 0x9803f000、Wrapper 0x9803ff00 |
| [Kylin_USB2.0_arch_spec_draft.pdf](https://download.banana-pi.dev/d/ca025d76afd448aabc63/files/?p=/Documents/BPI-W2/Kylin_USB2.0_arch_spec_draft.pdf&dl=1) | 20 | USB 2.0 封装寄存器 |
| [Kylin_USB3.0_arch_spec_draft.pdf](https://download.banana-pi.dev/d/ca025d76afd448aabc63/files/?p=/Documents/BPI-W2/Kylin_USB3.0_arch_spec_draft.pdf&dl=1) | 49 | USB 3.0 封装与控制寄存器 |
| [Kylin_PCIE_arch_draft.pdf](https://download.banana-pi.dev/d/ca025d76afd448aabc63/files/?p=/Documents/BPI-W2/Kylin_PCIE_arch_draft.pdf&dl=1) | 32 | PCIe 根控制器和桥接寄存器 |

尚未找到覆盖全芯片的完整 TRM。缺少系统性的 SB2 同步、CPU 启动、DDR 训练和网络交换引擎编程资料。建议向板厂索取对应 PCB 版本的原理图、PHY 供电与时序、SATA 供电页及 4.9.282+ 对应内核源树和补丁。


## 主线和补丁来源

- [Linux RTD1296](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/realtek/rtd1296.dtsi) 包含 CPU 和定时器定义，[RTD129x](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/realtek/rtd129x.dtsi) 描述共用总线、串口等。核对目标版本的 [Realtek 构建清单](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/realtek/Makefile)，注意区分上游支持与下游补丁。
- [JalenLin/BPI-W2-linux 固定提交](https://github.com/JalenLin/BPI-W2-linux/tree/70178c17b2f7591b38190755da2aa2f185fb90ec) 用于 6.18.55 对照。[Armbian RTD129x 7.3 补丁集](https://github.com/armbian/build/tree/c52090081bfeaae051f6fdd409ad8cd813bb4ec3/patch/kernel/archive/realtek-rtd129x-7.3) 用于 7.4 预检。不要叠加两套补丁。
- [复现步骤与校验值](verification.md) · [板级差异及启动风险](hardware.md)
