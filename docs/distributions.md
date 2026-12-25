# 从内核到 OpenWrt 与 iStoreOS

内核能启动后，还要让发行版正确识别主板、装载模块、配置网口并生成可恢复的系统镜像。建议先用 BusyBox initramfs 验证启动，再用外部 Debian ARM64 根文件系统跑负载。完成硬件验证后接入 OpenWrt，最后复用相同的板级支持构建 iStoreOS。Debian 是可选的测试环境。

## 目标平台

| 已检查的构建配置 | 该目录的内核系列 | 结论 |
| --- | --- | --- |
| [iStoreOS r16974](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/rtd129x/target.mk) | 4.9 | 有 ARM64 RTD129x NAS 子目标，保留作为参考 |
| [iStoreOS 25.12](https://github.com/istoreos/istoreos/blob/istoreos-25.12/target/linux/realtek/Makefile) | 6.12 | 此处为 Realtek MIPS 交换机平台 |
| [OpenWrt main](https://github.com/openwrt/openwrt/blob/main/target/linux/realtek/Makefile) | 6.18 | 该目录下的 RTL 系列子目标未包含 RTD129x |

后两项为 2026-12-25 检查时的分支快照。建议为 Realtek ARM64 建立独立 target，暂名 `realtek-rtd`，子目标 `rtd129x`，设备配置 `ars2`。避免覆盖交换机目标。实际落地时为每个发行版固定提交，核对通用补丁、目标补丁和 kmod 是否支持所选内核。

## 适配顺序

1. **内核和模块。** 定义 arm64 / Cortex-A53、内核版本、配置片段、补丁顺序及 DTB 列表。启动必需的控制器、根文件系统与控制台驱动内置。先生成内存测试镜像，后续才接入安装包。
2. **用户空间。** 通用系统调用稳定，BusyBox、SSH、Samba、LuCI 等多数可以复用源码。按目标发行版重建或选用匹配 ABI、libc、软件源的包。原厂 rootfs 的隔离副本可用于兼容性试验，重点检查厂商私有 ioctl、procfs、sysfs 和 [rtk-init](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/package/boot/rtk-init/Makefile)。
3. **网络。** 原厂 [99-default_network](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/base-files/etc/board.d/99-default_network) 匹配旧板名，识别到平台 eth1 时把 eth0 设为 WAN、eth1 设为 LAN。新树的板名和探测顺序会改变。先断开公网，逐口插拔，把物理口和 MAC 来源映射到 board.d 脚本。验证重启后 LAN 管理、DHCP、WAN、PPPoE、防火墙和转发。
4. **存储和应用。** 按稳定标识挂载分区，检查 overlay、文件系统、UAS、Samba 和磁盘休眠。Docker 需验证 cgroups、namespaces、OverlayFS、veth、bridge、netfilter 和 seccomp。Jellyfin 硬解依赖另行验证的多媒体驱动和用户态接口。
5. **iStoreOS。** 先检查 LuCI、软件源和插件依赖，再测 iStore 安装、升级、卸载，以及磁盘管理、风扇、按键和灯。通用容器功能与专用硬解独立验收。

## 模块与升级

[Linux 驱动接口说明](https://docs.kernel.org/process/stable-api-nonsense.html)区分用户空间 ABI 与内核内部接口。[OpenWrt kernel.mk](https://github.com/openwrt/openwrt/blob/main/include/kernel.mk) 和 [iStoreOS kernel.mk](https://github.com/istoreos/istoreos/blob/istoreos-25.12/include/kernel.mk) 为 kmod 指定精确的内核依赖。即使版本号相同，配置相关的 vermagic 也可能不同。

- 将内核、DTB、模块、对应的软件包索引及摘要作为一组发布。首版可以内置必要模块，后续维护配套 kmod 源。避免混用原厂 4.9 模块或强制忽略依赖。
- 原厂 [install.img 打包逻辑](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/image/Makefile) 涉及 emmc.Image、rtd-129x.dtb、rootfs.bin、固件表、救援文件和 bootloader.tar。先查清每个文件的实际写入行为。安装包和 sysupgrade 镜像不可混用。
- 发布前检查板型、硬件修订、分区容量、镜像完整性及配置迁移。用备用设备验证拒绝错误镜像、冷启动、故障回退和救援。完成前不启用在线升级。
- 内核升级时固定新基线，复查已进主线的补丁并删除重复实现，执行补丁试贴、全量编译、DT 检查、单外设与组合回归。保留上一个通过实测的完整产物集。
