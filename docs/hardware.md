# ARS2 硬件与启动分析

[厂商规格](https://doc.linkease.com/zh/guide/easepi-ars2/)列出 Realtek RTD1296、四核 Cortex-A53、4 GB DDR4、8 GB eMMC、双千兆、双 USB 3.0、常规 SATA 和 M.2 SATA。两个盘位都走 SATA。原厂主树中两路 PCIe 均关闭，首轮无需移植 PCIe 或 NVMe。

## 从原厂 BSP 到新版 Linux

引导器完成内存初始化，将内核和设备树交给 Linux。设备树声明地址、中断、时钟和接线。Linux 依靠 `compatible` 等信息匹配驱动，由驱动操作寄存器、处理中断与 DMA。移植时优先复用通用子系统，例如主线 AHCI 搭配 Realtek SATA PHY 驱动。再从旧 BSP 中核对初始化时序和芯片特例。

两个板子共用 RTD1296，板级差异集中在内存、供电和外围接线。下文对照 [ARS2 r16974 主树](sources.md)、同版本原厂实机和 JalenLin 的 W2 6.18.55 补丁版。驱动表中的编号按 [7.4 预检](verification.md) 所用的 Armbian 系列标注。[6.18.55 的补丁顺序](linux-6.18.md)单独记录。

| 原厂固件成员 | 字节 | 用途 | 独立 GMAC / NAT 控制器 |
| --- | ---: | --- | --- |
| `rtd-129x.dtb` | 49,086 | 主系统 | 关 / 开 |
| `rescue.emmc.dtb` | 55,965 | eMMC 救援 | 开 / 关 |
| `rescue.dtb` | 51,039 | GOLD 救援 | 关 / 开 |

救援树的型号字符串不用于判定芯片。

## 原厂系统实机基线

2026-12-26 通过 [SSH 只读采集](../scripts/collect-stock.sh)核对一台 4 GB ARS2。原厂内核为 4.9.282+，固件为 21.02.3 r16974-17b7b13984。以下结果只代表该机原厂系统，原始 FDT、日志与设备标识均保留在本地。

| 检查项 | 观察结果 | 对 6.18.55 的影响 |
| --- | --- | --- |
| 芯片和四核 | RTD1296 B01，四核从 EL2 启动。四个 CPU 节点均使用 `rtk-spin-table` 和 `0x9801aa44` | 保留 32 位 MMIO 释放路径，先验证单核 |
| 串口 | `earlycon=uart8250,mmio32,0x98007800`，`ttyS0,115200`，接管时识别为 16550A | 保留 UART0。原厂日志出现 SB2 无效访问 `0x9801b2f8`、`0x9801b210` 和 `0x9801b634`，前两处在 UART1 范围内，首轮保持 UART1 关闭 |
| 内存图 | `/proc/iomem` 的 System RAM 为 `[0, 0x98000000)` 和 `[0x98200000, 0xffff0000)`。内核代码起点 `0x00280000`，内核数据末尾 `0x0107dfff` | 与安装包 Image 的相对区间吻合。System RAM 内仍有保留区，不能只凭这两行选加载地址 |
| eMMC 与 USB | `mmc0` 以 HS200 识别，根分区为 `mmcblk0p1`。两个 xHCI 控制器共享 GIC 中断号 53 | 先保持 eMMC 和 USB 不探测。GIC 号 53 对应设备树 SPI 21 |
| SATA | 原厂 AHCI 双端口，`ata1` 协商 6 Gbps，`ata2` 未建立链路 | 未确认接口与物理盘位映射。正常关机、断电并隔离数据盘后才能做新内核硬件测试 |

运行时 FDT 为 53,248 字节。主树的 13 条头部保留项全部保留，另有以下 5 条。区间均不含右端点。

| 新增区间 | 实机依据 | 处理 |
| --- | --- | --- |
| `[0x02100000, 0x0210d000)` | 起点与安装包的主树目标相同，长度与运行时 FDT 相同 | 包含在低端固件保留区 |
| `[0x30000000, 0x30900000)` | `/chosen/logo-area` 和启动日志均报告 9 MiB，`free_logo_reserved_region` 为 0 | 从 RAM 声明中去掉，同时增加头部保留项 |
| `[0x01b00000, 0x02000000)` | 与音频固件起点一致，范围扩到 5 MiB | 包含在低端固件保留区 |
| `[0x00020000, 0x00100000)` | `/rtk_boot/resume-entry-addr` 从 `0x21000` 改为 `0x20000` | 最低 1 MiB 全部排除 |
| `[0x10100000, 0x11000000)` | 与 SoC 的 TEE 节点一致 | 保留 TEE 的 `no-map` |

其余差异为 `/gmac@98016000` 新增 `local-mac-address`，`/chosen` 新增 `nasargs` 和 `linux,stdout-path`。旧串口路径为 `/serial0@98007800`。新内核优先读取标准 `stdout-path`，仍需确认引导器不会覆盖它。`memory@0/reg` 和 `chosen/bootargs` 没有变化。实际命令行另含 earlycon、fbcon 和 console。原厂 CMA 位于 `[0x20000000, 0x30000000)`，这项动态分配不会沿用到测试内核。

## 内存边界与从核释放

**已核实的地址重叠**　安装配置把 emmc.Image 的目标写为 `0x03000000`，落在主 DTB 的 `[0x02600000, 0x03200000)` 保留区。下一段保留区从 `0x03200000` 开始。配置还列出主 DTB 目标 `0x02100000` 和音频固件目标 `0x01b00000`。这些是安装包中的目标值，不能推导出新内核的安全加载位置或 eMMC 写入偏移。

**6.18.55 离线核对**　从 r16974 的 `omv/bootloader.tar` 提取的 `uboot.bin`（SHA-256 为 `0768143d9833c507c267b550dc9067994728c2a1b4d4a60ea7f2094c8305f3ba`）包含 U-Boot 2015.07。核对文件偏移 `0x9efc–0x9f4c` 的 ARM64 指令、[原版 booti_setup](https://github.com/u-boot/u-boot/blob/v2015.07/common/cmd_bootm.c#L617-L649) 和 [Realtek 补丁](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/package/boot/uboot-realtek/patches/901-realtek.diff#L7330-L7410)，能看到运行目标按第一块 DRAM 起点加镜像头 `text_offset` 计算。若与输入位置不同，会按 `image_size` 搬移。两个字段按低 32 位使用。实机引导器版本和 DRAM 起点仍需串口确认。

| 未压缩 Image | 相对 DRAM 起点的偏移 | 有效长度 | 说明 |
| --- | --- | --- | --- |
| 原厂 `emmc.Image` | `0x00280000` | `0x00dfe000` | 相对末端为 `0x0107e000`，不含末端 |
| 上游 6.18.55 | `0` | 随构建变化 | 若 bank 0 从零开始，搬移会覆盖低端保留区 |
| [ARS2 测试内核](../kernel/6.18/ars2.patch) | `0x00400000` | 从镜像头读取 | 保持 2 MiB 对齐，落在原厂相对区间内，[测试](../scripts/check-6.18.py)限制末端不超过原厂值 |

这里的偏移仅用于适配上述旧版 `booti`。不要把它当作加载命令的地址。还需核实整个源缓冲区可读至 `image_size`，该长度可能大于文件大小。两个区间都不能压到固件、引导器自身或 DTB。

原厂主 DTB 的第 13 条保留项为 `0x14200000 + 0x09200000`，与旧源码注释的起点不同。[测试树](../kernel/6.18/rtd1296-easepi-ars2.dts)只声明 `[0x00100000, 0x01b00000)`、`[0x20000000, 0x30000000)` 和 `[0x30900000, 0x40000000)` 三段 RAM，共 529 MiB。SoC 的音频固件保留项到 `0x01fbe000` 为止，新增的 `/memreserve/` 从这里一直保留到 `0x20000000`，并为 RPC、TEE 和 RBUS 保留 `no-map`。原厂的内核及 DTB 装载目标都落入这个保守预留范围，不能照搬。原厂高地址的四条保留项均在首轮 1 GiB 窗口之外。扩容前必须逐项补回。

在零起始 RAM 的虚拟机中复现了两类问题。引导器若扩大 `memory/reg`，再把 DTB 放入媒体池，Linux 6.18 的 `early_init_dt_reserve_memory()` 会因 DTB 已被预留而拒绝整段 `no-map`。头部保留项允许重叠，能防止内核随后分配该区。另一种情况是 `/chosen` 留有旧 initrd 的起止地址。仅开 `CONFIG_INITRAMFS_FORCE` 仍会释放这部分内存。[ARS2 补丁](../kernel/6.18/ars2.patch)在该选项开启且板型匹配时跳过这对地址。上述保护无法撤销引导器在跳转前已经写入的数据，仍须核实实际加载位置。

**待验证**　用冷启动日志和 `bdinfo` 补齐引导器内存布局，对照已采集的 FDT 和 `/proc/iomem`。为 Image、DTB、固件、引导器自身、重定位及临时缓冲区各列起止地址。查清跳转前后是否搬移镜像或调整保留区。任何用途不明的重叠都应暂停启动。

| 项目 | ARS2 与 W2 的差异 | 移植处理 |
| --- | --- | --- |
| 可用内存 | ARS2 主树声明从 0 起长 0xffff0000，安装包有 13 条 memreserve，实机运行时有 18 条。W2 的 2 GiB 树到 0x80000000 截止。 | 首次只声明已确认的低端 RAM，保留固件占用。恢复高地址前复核 GIC 0xff011000 和 0xff012000、音视频池、OP-TEE 与 CMA。 |
| 四核启动 | 两板从核释放地址均为 0x9801aa44，位于 RBUS 0x98000000–0x981fffff。原厂用 rtk-spin-table，W2 改用 spin-table。 | 保留 RBUS 的 no-map。核查 0005 的 32 位 MMIO 写入分支及 0006 的 CPU 节点。误判为普通 RAM 会影响从核释放。 |
| DMA 一致性 | 原厂根兼容串为 Realtek,rtd-1296。W2 的 SB2 同步代码检查小写 realtek,rtd1296。 | 新树使用独立板级标识并包含小写 SoC 兼容串。核对 0018 和启动日志中的 SB2 同步状态，确认后再测 DMA 外设。 |

原厂同时保留了 0x01b00000 附近的音频固件区和多段视频池。W2 还有 0x0f900000 开始的 5 MiB 音频区，不能直接照搬。先确认固件实际驻留位置，再讨论释放保留内存。补丁 0005 依据地址是否映射成普通 RAM 选择访问方式，0x9801aa44 需要按 32 位设备寄存器处理。

## 原厂 Bootloader 能否临时启动

原厂包内有 FSBL、硬件初始化文件和 U-Boot 2015.07，默认参数含 `bootcmd=bootr`、`bootdelay=0` 和 `baudrate=115200`。[Realtek 适配补丁](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/package/boot/uboot-realtek/patches/901-realtek.diff#L6904-L6980) 显示 `rtk_call_booti()` 会处理 FDT、启动参数并调用 `do_booti()`。内部调用无法证明实机允许中断或执行外部镜像。

| 实机观察 | 下一步 |
| --- | --- |
| 能进入控制台 | 记录 version、help、printenv、bdinfo 中可用的只读输出。核对加载命令、镜像格式、校验要求、FDT 传递方式与看门狗。对日志中的凭据脱敏。 |
| 能加载文件且支持 booti | 优先使用未压缩 Image，内置 initramfs，另传 ARS2 DTB。按 [arm64 引导规范](https://docs.kernel.org/arch/arm64/booting.html) 核对 2 MiB 对齐基址、text_offset、image_size 和 DTB 对齐。加载后复核地址与长度。 |
| 仅支持 bootm 或 bootr | 查清实际支持的封装、签名、入口及是否强制读取固定分区。只有确认可从 RAM 一次性启动才继续。[booti 文档](https://docs.u-boot.org/en/latest/usage/cmd/booti.html) 仅供核对参数。 |
| 无法中断、拒绝镜像或地址不明 | 保留串口记录，继续离线编译，查厂商支持的临时启动方式。停止所有试写，不改环境、不换引导器。 |

## 关键驱动

| 模块 · 难度 | 已有依据 | 首轮策略与风险 |
| --- | --- | --- |
| UART0 · 低 | 两板均为 0x98007800、27 MHz、寄存器移位 2、32 位访问。 | 核对引脚与电平后先只接收。启用 DW 8250、串口控制台及 earlycon。 |
| 中断、SMP、SB2 · 高 | 7.4 预检涉及 0003–0006、0010、0018、0023，覆盖中断复用、从核、时钟、写屏障及 GPIO 资源。 | 先单核定位早期故障，再启四核。确认定时器中断持续增长，检查资源冲突和设备探测延迟。 |
| eMMC · 中高 | 同为 0x98012000、SPI 42。原厂关闭 SD，W2 把 SD 设为 mmc0，eMMC 设为 mmc1 并启用 HS200。 | 检查 0014，关闭闲置 SD，固定别名，按 CID 和分区表识别介质。先限速只读，后测相位调谐。 |
| USB · 中 | ARS2 在 0x98020000、0x981f0000 使用 Host，关闭 0x98029000。W2 第一口为外设模式，另开 USB 2.0。 | 按 ARS2 配置双 Host，审查 0025–0028 对 W2 的修改，核对 PHY、VBUS 与 ISO 2，保留原厂线刷能力。 |
| 双千兆 · 高 | 原厂主树关闭独立 GMAC，启用 NAT 控制器。eMMC 救援树相反。W2 用 r8169soc 接内置 PHY，另以端口 5 接外置 PHY。 | 先测 GMAC 0x98016000，再测 0x98060000。检查 0008、0019、0043，读取 MDIO 地址 1 的 PHY ID，核对供电及 RGMII 延时。勿直接套用 W2 的 1.8 V 配置。 |
| SATA 双盘 · 高 | AHCI 0x9803f000、SPI 28，PHY 0x9803ff00。每口 48 个参数中有 45 个写入字与 W2 对应，接收灵敏度仍有差异。 | 检查 0020、0022 和芯片修订版。MISC 11、12 在原厂为指示灯。查清盘位供电后再接盘，禁止照搬 W2 的 GPIO 56。 |
| 温控、供电 · 高 | G2227 位于 I²C 地址 0x12，DC2 供 CPU。两板低频电压不同。原厂风扇为 MISC 15。 | 保持启动电压，先验证温度读数、散热及热重启。待 0015–0017、L2 联动与复位均通过后再试 DVFS。 |
| 灯与按键 · 中 | 绿灯、红灯为 MISC 97、98，复位键为 MISC 100，电源键为 ISO 5。 | 按新控制器的 GPIO 单元格式转换。先查极性和复用，再观察事件，首轮禁用长按复位动作。 |

## 双网口与转发

本次把网线从靠近电源的端口换到另一端口时，原厂日志先记录 `eth0` 断开，再记录 `eth1` 上线并加入 `br-lan`。再次拔插后，`eth1` 同步断开和上线，直连电脑获得 DHCP 地址并可访问后台。结合[官方网口定义](https://doc.linkease.com/zh/guide/easepi-ars2/quick.html)，这台机器原厂系统的近电源口为 WAN，另一口为 LAN。移植后要重新验证接口名。

原厂日志显示 MAC4 / MAC5 的 PHY 地址为 4 / 1，为地址 1 的 RTL8211F 设置 LED 模式。RGMII 电压配置为 1.8 V，TX/RX 延时为 0/4 档，每档 0.5 ns，即 0/2 ns。这是驱动报告的配置，供电电压和实际时序仍需核对。W2 的 [nat-eth.dtsi](https://github.com/JalenLin/BPI-W2-linux/blob/70178c17b2f7591b38190755da2aa2f185fb90ec/dts/nat-eth.dtsi#L15-L16) 选择 `rgmii-id`，假定 PHY 硬件已开启 RX 延时。`nat_pads_init()` 固定写入 W2 的复用和驱动强度。启用前要核实 ARS2 的引脚配置及 MAC、PHY 各自施加的延时，避免重复延时。

**控制器启用、双口通信、硬件 NAT 是三个不同的验证项。** 原厂树有 `offload_enable=1`，但 SDK 配置启用了 `CONFIG_RTL_HW_L2_ONLY`，关闭了 `CONFIG_RTL_HW_NAPT` 和 `CONFIG_RTL_HARDWARE_NAT`。不能据此声称原厂已经启用三层硬件 NAT。W2 的端口 5 驱动提供普通网卡功能，不提供硬件转发卸载。

## 设备树对照数据

- [控制器地址、中断和节点状态](data/controllers.tsv)。按父总线 ranges 还原地址。SPI 是 GIC 设备树参数，USB 角色需另看 dr_mode。
- [SATA PHY 参数](data/sata.tsv)。表中 `-` 表示该项不适用。原厂两个端口共用相同的参数。W2 把 0x1000 字节拆为 AHCI 的 0xf00 和 PHY 的 0x100。固定表匹配 45/48，TX 驱动表匹配 6/6，寄存器 0x03 的接收参数受芯片修订版影响。匹配只表示写入字出现在表中，未验证执行顺序和稳定性。
- [CPU 电压表](data/opp.tsv)。低频档电压存在差异，W2 设置的低压下限用于改善热重启。未验证电源、温度和 L2 联动前保持启动电压。
- [原厂板级 DTS](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/dts-4.9/ars2.dts#L20-L29) 明确取消两个 SATA 端口的 GPIO 供电控制。MISC 11/12 用作指示灯。不要从 W2 引入 GPIO 56。LED 97/98 和风扇 15 为高电平有效。转换 GPIO 时按新控制器的单元定义重写引用。
