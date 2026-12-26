# EasePi ARS2 Linux

本项目为 EasePi ARS2 移植 Linux 6.18。这台基于 Realtek RTD1296 的小主机有两个千兆网口和两个 SATA 盘位，既能做软路由，也能做 NAS。我们的目标是让新版 [OpenWrt 和 iStoreOS](docs/distributions.md) 支持这块主板，同时保留原厂救援入口。

即使手边没有 ARS2，你也可以[在电脑上编译 ARM64 内核，用 QEMU 虚拟机试运行](#在电脑上复现一次启动)。

> [!IMPORTANT]
> Linux 6.18.55 已通过四项 QEMU 启动测试，尚未在 ARS2 实机上启动。仓库没有可刷固件。请勿在设备上加载测试镜像、写入 eMMC 或修改启动环境。

## 为什么先从内存启动

首轮实机验证要看两次启动。第一次，我们要用原厂引导器 U-Boot 把 Linux 6.18 临时载入内存，通过串口进入命令行。随后重启，ARS2 应当照常从板载存储 eMMC 启动[原厂 Linux 4.9.282+](docs/hardware.md#原厂系统实机基线)。

测试镜像内置了 BusyBox 和[启动脚本](kernel/6.18/init)，无需挂载原厂系统分区就能检查 CPU 和内存。首轮测试暂不启用网口、USB 和磁盘。

## 在电脑上复现一次启动

[Banana Pi BPI-W2](docs/sources.md#同芯片参考源码和图纸) 和 ARS2 使用同一款芯片。JalenLin 已经为 BPI-W2 适配了 Linux 6.18.55。我们的[构建脚本](scripts/build-6.18.sh)复用其中一部分驱动，再应用 [ARS2 专用补丁](kernel/6.18/ars2.patch)。

在 x86-64 Linux 或 Windows 的 WSL Ubuntu 中克隆仓库。按[构建指南](docs/linux-6.18.md#复现)安装工具，将 Linux、BPI-W2 和 BusyBox 的源码包下载到 `downloads/`。无需原厂固件。

在 Linux 文件系统上预留至少 4 GiB 空间。为 `$work` 选择一个尚不存在的目录，仓库和构建目录的路径都不能含空格。在仓库根目录执行以下命令。

```bash
work="$HOME/ars2-6.18.55"
bash scripts/build-6.18.sh downloads "$work"
python3 scripts/check-6.18.py "$work"
```

构建完成后，`$work/out/` 里会有两份内核镜像和配套的 [ARS2 设备树](kernel/6.18/rtd1296-easepi-ars2.dts)。单核版 `Image` 和四核版 `Image-smp` 的配置只差一个控制 CPU 数量的启动参数 `maxcpus`。

[验证脚本](scripts/check-6.18.py)依次启动两份镜像，检查能否进入命令行并重启。后两次测试模拟引导器改写和保留内存布局的情况，检查内核能否避开固件占用的区域。

验证通过后，在同一个终端里查看 `Image-smp` 的串口日志。

```bash
grep -E '^(EasePi ARS2 RAM test|Online CPUs:)' "$work/out/Image-smp.log"
```

```text
EasePi ARS2 RAM test
Online CPUs: 0-3
```

第一行由镜像里的 `/init` 打印，说明内核已经启动了用户空间。第二行表示四个虚拟 CPU 都已上线。QEMU 用虚拟机的设备树启动，串口和中断控制器与 ARS2 不同，相关驱动仍需实机验证。

## 4 GB 的 ARS2，为什么只给内核 529 MiB？

最后一项测试把 ARS2 设备树中的内存布局放进虚拟机，检查 Linux 实际识别到的内存。这个布局决定了哪些内存可以使用，哪些要留给固件。

我们[从源码重建了原厂设备树](docs/verification.md#ars2-原厂主树)，结果与安装包中的文件逐字节一致。再从一台 4 GB 的 ARS2 读取启动时交给 Linux 的设备树，却发现它多了五条内存保留记录。其中一条为开机画面留出了 9 MiB。只看安装包，就可能把这块仍在使用的内存分配出去。

首轮测试把范围限制在最低的 1 GiB，避开已知保留区后，只向内核开放其中三段内存。你可以在 `$work/out/Image-banks.log` 中找到这三段 `System RAM`，与[实机内存布局](docs/hardware.md#内存边界与从核释放)逐段对照。

## 离实机启动还差什么？

原厂安装包指定的内核加载地址落在保留区内。要确定新内核能放在哪里，还需要通过串口确认 U-Boot 如何搬移内核和设备树。核实加载范围和救援路径后，我们会按[实机验证计划](docs/roadmap.md)先尝试单核启动，确认能回到原厂系统，再验证四核和外设。

如果你有 ARS2，可以先[只读采集原厂系统信息](docs/roadmap.md#电脑直连原厂系统)，对照不同固件的内存布局。若已有串口记录，欢迎在 [GitHub Issues](https://github.com/igaozp/easepi-ars2-linux/issues) 分享主板版本、已确认的串口针脚与电平，以及原厂冷启动时的 U-Boot 版本和内存信息。

如果在电脑上构建或测试失败，请在 Issue 中附上系统版本、执行的命令和第一处报错。公开日志片段前，先移除 MAC 地址、序列号和凭据。原始日志、实机导出的设备树和备份请留在本机。
