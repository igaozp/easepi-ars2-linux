# ARS2 硬件与启动分析

[厂商规格](https://doc.linkease.com/zh/guide/easepi-ars2/)列出 Realtek RTD1296、四核 Cortex-A53、4 GB DDR4、8 GB eMMC、双千兆、双 USB 3.0、常规 SATA 和 M.2 SATA。两个盘位都走 SATA。原厂主树中两路 PCIe 均关闭，首轮无需移植 PCIe 或 NVMe。

## 从原厂 BSP 到新版 Linux

引导器完成内存初始化，将内核和设备树交给 Linux。设备树声明地址、中断、时钟和接线。Linux 依靠 `compatible` 等信息匹配驱动，由驱动操作寄存器、处理中断与 DMA。移植时优先复用通用子系统，例如主线 AHCI 搭配 Realtek SATA PHY 驱动。再从旧 BSP 中核对初始化时序和芯片特例。

两个板子共用 RTD1296，板级差异集中在内存、供电和外围接线。下文的 ARS2 指 [r16974 主树](sources.md)，W2 指 JalenLin 的 6.18.55 补丁版。资料仅支持静态判断。补丁编号按 [7.4 预检](verification.md) 所用的 Armbian 系列标注。

| 原厂固件成员 | 字节 | 用途 | 独立 GMAC / NAT 控制器 |
| --- | ---: | --- | --- |
| `rtd-129x.dtb` | 49,086 | 主系统 | 关 / 开 |
| `rescue.emmc.dtb` | 55,965 | eMMC 救援 | 开 / 关 |
| `rescue.dtb` | 51,039 | GOLD 救援 | 关 / 开 |

救援树的型号字符串不用于判定芯片。安装包内的树可能被引导器改写，需与运行时 FDT 对照。

## 内存边界与从核释放

**已核实的地址重叠**　安装配置把 emmc.Image 的目标写为 `0x03000000`，落在主 DTB 的 `[0x02600000, 0x03200000)` 保留区。下一段保留区从 `0x03200000` 开始。配置还列出主 DTB 目标 `0x02100000` 和音频固件目标 `0x01b00000`。这些是安装包中的目标值，不能推导出新内核的安全加载位置或 eMMC 写入偏移。

**待验证**　对齐冷启动日志、引导器内存布局、运行时 FDT 和原机 `/proc/iomem`。为 Image、DTB、固件、引导器自身、重定位及临时缓冲区各列起止地址。查清跳转前后是否搬移镜像或调整保留区。任何用途不明的重叠都应暂停启动。

| 项目 | ARS2 与 W2 的差异 | 移植处理 |
| --- | --- | --- |
| 可用内存 | ARS2 主树声明从 0 起长 0xffff0000，含 13 条 memreserve。W2 的 2 GiB 树到 0x80000000 截止。 | 首次只声明已确认的低端 RAM，保留固件占用。恢复高地址前复核 GIC 0xff011000 和 0xff012000、音视频池、OP-TEE 与 CMA。 |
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

原厂主树将 MAC4 / MAC5 的 PHY ID 配为 4 / 1，带有 RTL8211F 相关字段。W2 端口 5 通过 RGMII 接外置 PHY，采用 1.8 V 设置。ARS2 的真实型号、电压和时延待查。用隔离网络逐口核实，避免直接接入公网。

**控制器启用、双口通信、硬件 NAT 是三个不同的验证项。** 原厂树有 `offload_enable=1`，但 SDK 配置启用了 `CONFIG_RTL_HW_L2_ONLY`，关闭了 `CONFIG_RTL_HW_NAPT` 和 `CONFIG_RTL_HARDWARE_NAT`。不能据此声称原厂已经启用三层硬件 NAT。W2 的端口 5 驱动提供普通网卡功能，不提供硬件转发卸载。

## 设备树对照数据

- [控制器地址、中断和节点状态](data/controllers.tsv)。按父总线 ranges 还原地址。SPI 是 GIC 设备树参数，USB 角色需另看 dr_mode。
- [SATA PHY 参数](data/sata.tsv)。表中 `-` 表示该项不适用。原厂两个端口共用相同的参数。W2 把 0x1000 字节拆为 AHCI 的 0xf00 和 PHY 的 0x100。固定表匹配 45/48，TX 驱动表匹配 6/6，寄存器 0x03 的接收参数受芯片修订版影响。匹配只表示写入字出现在表中，未验证执行顺序和稳定性。
- [CPU 电压表](data/opp.tsv)。低频档电压存在差异，W2 设置的低压下限用于改善热重启。未验证电源、温度和 L2 联动前保持启动电压。
- [原厂板级 DTS](https://github.com/istoreos/istoreos/blob/17b7b13984454be9ccae46d7862af37504a3a98a/target/linux/realtek/dts-4.9/ars2.dts#L20-L29) 明确取消两个 SATA 端口的 GPIO 供电控制。MISC 11/12 用作指示灯。不要从 W2 引入 GPIO 56。LED 97/98 和风扇 15 为高电平有效。转换 GPIO 时按新控制器的单元定义重写引用。
