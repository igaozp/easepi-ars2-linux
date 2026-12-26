# EasePi ARS2 · Linux 6.18.55 临时启动候选

**已完成 ARM64 交叉编译、ARS2 实机内存布局核对和 QEMU 串口测试。6.18.55 尚未在 ARS2 上启动。** 当前布局依据[一台 RTD1296 B01 原机](hardware.md)。换机或更换固件后请按[路线图阶段 0](roadmap.md)重新采集。核实加载区间、引导器和恢复路径前，请勿加载镜像、写入 eMMC 或修改启动环境。

## 复现

在 x86-64 Linux 或 WSL Ubuntu 中从仓库根目录执行。构建目录用 Linux 原生文件系统，路径不含空格，预留 4 GiB 以上。脚本要求新目录，保留内核源码、构建配置和日志，便于复查。使用系统已安装的交叉工具链即可，不需要 Docker 和原厂固件。

Ubuntu 24.04 所需工具如下。若本机装有 `gcc-multilib`，先看 apt 的变更清单，交叉编译器与它可能冲突，可改用独立环境。

```bash
sudo apt install build-essential gcc-aarch64-linux-gnu libc6-dev-arm64-cross \
    bc bison flex git curl xz-utils bzip2 cpio rsync kmod libelf-dev libssl-dev \
    device-tree-compiler python3-venv python3-dev swig qemu-system-arm
python3 -m venv "$HOME/.venvs/ars2"
source "$HOME/.venvs/ars2/bin/activate"
python3 -m pip install dtschema==2026.12
```

首次下载约 151 MiB。构建脚本会在解包前校验三个归档的 SHA-256。已经准备好归档时可直接离线构建。

```bash
mkdir -p downloads
curl -fL --retry 3 -o downloads/linux-6.18.55.tar.xz https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.18.55.tar.xz
curl -fL --retry 3 -o downloads/w2.tar.gz https://codeload.github.com/JalenLin/BPI-W2-linux/tar.gz/70178c17b2f7591b38190755da2aa2f185fb90ec
curl -fL --retry 3 -o downloads/busybox-1.37.0.tar.bz2 https://busybox.net/downloads/busybox-1.37.0.tar.bz2

work="$HOME/ars2-6.18.55"
JOBS=12 bash scripts/build-6.18.sh downloads "$work"
python3 scripts/check-6.18.py "$work"
```

如果已用 [collect-stock.sh](../scripts/collect-stock.sh) 获取原机的 `live.dtb`，可在验证命令后附上该文件。将示例中的目录名替换为脚本实际输出。此检查只读本机文件，不连接设备。

```bash
python3 scripts/check-6.18.py "$work" private/ars2-stock.XXXXXXXX/live.dtb
```

脚本假设引导器可能扩大 `memory/reg`，逐项验证原机保留区在 `linux,usable-memory-range` 之外，或由测试树的头部保留表覆盖。本次实机 FDT 的 18 条头部保留项和 3 个保留节点均通过。目录归档 `live-tree.tar` 不含原始保留表，无法用于这项验证。

[构建脚本](../scripts/build-6.18.sh) 从 [Linux 6.18.55](https://cdn.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc) 开始，按顺序应用 [W2 固定提交](https://github.com/JalenLin/BPI-W2-linux/tree/70178c17b2f7591b38190755da2aa2f185fb90ec) 的 0003–0010、0014、0015、0018–0020、0022 和配套源码。0007 为 eMMC 补丁提供上下文，SD 保持关闭。另加入 [ARS2 补丁](../kernel/6.18/ars2.patch)、[板级 DTS](../kernel/6.18/rtd1296-easepi-ars2.dts) 和本地绑定。使用 [alldefconfig 配置片段](../kernel/6.18/ars2.config)，逐项检查 Kconfig 结果。没有合入 W2 的板级树、启动参数、调压表、影音驱动或 7.x 系列补丁。

## 产物和检查范围

构建结果保存在 `$work/out/`。2026-12-26 在 WSL Ubuntu 24.04 下使用 GCC 13.2.0、Binutils 2.42、内核自带 DTC、dtschema 2026.12、QEMU 8.2.2 和 [BusyBox 1.37.0](https://busybox.net/downloads/busybox-1.37.0.tar.bz2.sha256) 验证。固定构建时间后，两套独立构建目录中 9 项产物的 SHA-256 逐项一致。其他工具链构建的摘要可能不同。

| 文件 | 本次结果 | 用途 |
| --- | --- | --- |
| `Image` 与 `.config` | 9,292,288 字节，CPU 0 | 内置 `maxcpus=0`，跳过从核准备。6.18 的 arm64 在 `maxcpus=1` 下仍会调用 `cpu_prepare` |
| `Image-smp` 与 `config-smp` | 9,292,288 字节，CPU 0–3 | 仅将内置参数改为 `maxcpus=4`，单核实测通过后再考虑使用 |
| `rtd1296-easepi-ars2.dtb` | 5,517 字节 | 两份内核共用，UART0、IRQ mux、GIC、定时器、时钟、看门狗和温度传感器 |
| `modules.tar.gz` | 48 个模块 | 包含 GPIO、风扇、LED、eMMC、两个 MAC、USB、SATA 等，未放入 initramfs |
| `SHA256SUMS` | 9 项产物的校验值，不含测试日志 | `(cd "$work/out" && sha256sum -c SHA256SUMS)` |

两次 ARS2 内核编译均未出现编译器警告。BusyBox 各有 5 处忽略 `write` 或 `chown` 返回值的警告。另行构建的 W2 全量参考内核有 119 条编译警告。

[验证脚本](../scripts/check-6.18.py) 对 ARS2 DTB 执行 `CHECK_DTBS=1`、`dt-validate -m` 和关键属性检查，并核对内核头、内嵌配置和产物摘要。脚本按 `modules.order` 逐一核对归档里的模块路径和 `vermagic`，随后进行四次虚拟启动。

- 在 QEMU `virt`、四颗 Cortex-A53、GICv2、PL011 和 PSCI 上分别启动两份 Image。故意传入原厂 root、rootwait 和 CMA 参数，检查实际命令行、内置 /init、CPU 数、proc、sysfs、devtmpfs、交互 shell 和 `reboot -f`。串口记录保存在 `Image.log` 和 `Image-smp.log`。
- 在 QEMU `xlnx-versal-virt` 上用从零开始的 2 GiB RAM 模拟引导器扩大内存节点。将 ARS2 的板型标识、内存上限、保留表和 `no-map` 区移入虚拟机的设备树，加上实机的旧串口路径，再模拟传入 `[0x02200000, 0x02600000)` 的旧 initrd。检查内核未释放该区，且 `/proc/iomem` 保留了 27–512 MiB 的固件空间和 768–777 MiB 的开机画面区。日志为 `Image-memory.log`。
- 在同一虚拟机上用[仅供 QEMU 的引导代码](../scripts/qemu-banks.S)直接传入设备树，避免 QEMU 改写内存节点。检查 `/proc/iomem` 中三段 System RAM 的边界和测试树完全一致。日志为 `Image-banks.log`。引导代码里的地址只用于虚拟机。

两种虚拟机均保留各自的 CPU、串口和中断控制器，无法验证 RTD1296 的 UART、中断复用、SB2、spin-table、温控和硬件重启。

## 上板前还缺什么

- **内存与引导。** 首轮仅声明 1–27、512–768 和 777–1024 MiB 三段 RAM，合计 529 MiB。当前两份镜像的 `text_offset=0x00400000`，`image_size=0x00940000`。切勿将这两个值当作加载地址。需要对照[原厂引导分析](hardware.md)，用串口冷启动日志、`version`、`bdinfo` 和 `help` 核实引导器、加载方式和搬移区间。
- **首次启动。** `CONFIG_CMDLINE_FORCE` 和 `CONFIG_INITRAMFS_FORCE` 固定启动参数及根文件系统，串口参数取自 DTB 的 `serial0:115200n8`。shell 有本地 root 权限且不要求登录，仅供隔离测试。实机需要确认控制台交接、定时器、`SB2 sync on write barriers on`、温度、四核和重启回原厂。
- **散热。** 不调 CPU 电压和频率，不主动驱动风扇。先将原厂首个风扇阈值 85 °C 用作测试树的临界温度。传感器、关机和风扇均未实测，首次上电须确认散热，不要压测。
- **外设。** 测试树未启用存储、USB、以太网及板级 GPIO。原厂 RGMII 日志与 W2 的 1.8 V 配置相符，仍需验证实际供电、引脚复用和延时。盘位供电、USB VBUS、eMMC 时序和网口接线要逐项验证。没有生成安装包或可刷固件。
