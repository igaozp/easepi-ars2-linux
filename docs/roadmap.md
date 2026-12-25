# ARS2 内核升级路线图

目标是在保留原厂引导与救援路径的前提下，从 RAM 进入 ARS2 的串口 shell，四核在线，重启后能返回原厂系统。标记完成的项目仅代表对应的离线检查。

阶段 0 和 1 可以并行。阶段 2 需要[原机内存图](hardware.md)，阶段 3 必须先通过救援和临时引导检查。以下次数与时长是建议验收标准，尚未实测。

## 阶段 0 · 建立原机基线和恢复路径

- [ ] 记录板号、SoC 修订、固件和原始接口对应关系。断开公网和数据盘，确认串口电平、针脚与 115200 8N1 输出。
- [ ] 保存一次完整冷启动日志，核对引导器版本、可用命令、RAM 布局和启动参数。
- [ ] 导出运行时 FDT、内存图及分区表，逐项标出相对安装包的变化。
- [ ] 将配置、设备专属参数、引导与救援区域及 eMMC 可读镜像备份到另一台机器。记录容量和 SHA-256，抽查回读一致性。
- [ ] 在隔离网络进入原厂救援后台，仅检查可访问性。退出后确认原系统和原配置可正常启动。

**工作站采集示例（待实机验证）**　安装 dtc，设置 `ARS2_HOST` 为原机 SSH 目标。在仓库外保存，或放入默认忽略的 `private/`。原机未导出原始 FDT 时只保存设备树目录，标注缺少原始保留表。另行备份分区表和可恢复镜像。

```sh
set -eu
umask 077
: "${ARS2_HOST:?Set ARS2_HOST to the stock SSH target}"
mkdir -p private
cd private
mkdir ars2-stock
cd ars2-stock
ssh "$ARS2_HOST" 'uname -a; cat /etc/openwrt_release; cat /proc/cmdline; cat /proc/iomem; cat /proc/partitions; cat /proc/interrupts; dmesg' > stock.log
if ssh "$ARS2_HOST" 'test -r /sys/firmware/fdt'; then
  ssh "$ARS2_HOST" 'cat /sys/firmware/fdt' > live.dtb
  dtc -I dtb -O dts -o live.dts live.dtb
else
  ssh "$ARS2_HOST" 'cd /sys/firmware/devicetree/base && tar cf - .' > live-tree.tar
fi
sha256sum stock.log live* > SHA256SUMS
```

## 阶段 1 · 在主机上复现两套构建

- [x] 复编 ARS2 r16974 主设备树并与原厂安装包逐字节对比。见[离线验证](verification.md)。
- [ ] 在 [W2 固定提交](https://github.com/JalenLin/BPI-W2-linux/tree/70178c17b2f7591b38190755da2aa2f185fb90ec) 中依次运行 `make builder`、`make kernel-sources`、`make kernel`。留存 6.18.55 配置、Image、模块与 W2 DTB。
- [x] 核对完整 Linux 7.4 源码包和 Armbian 补丁归档，在临时副本修正 0018、0023 上下文。
- [x] 在干净的 7.4 源码树试贴 60 个编号补丁，复编 W2 DTB 并核对摘要。已记录 HDMI RX 警告。
- [ ] 从 arm64 defconfig 启用 Realtek 平台及所需补丁驱动。检查最终 .config 和实际编出的对象，完成 W2 的 Image、模块和 DTB 全量构建。

**通过条件**　两个分支都能从干净目录重复构建。记录源码提交、补丁顺序、交叉编译器版本、配置、完整日志和产物校验值。若 7.4 失败，先定位首个 C 编译或链接错误，避免把未启用的驱动记为通过。

## 阶段 2 · 构建 ARS2 最小启动镜像

- [ ] 新建 `rtd1296-easepi-ars2.dts` 并加入 Realtek DTB 构建清单。继承修补后的 SoC 树，仅启用串口、时钟、定时器、中断、内存与必要的复位和温控节点。
- [ ] 按阶段 0 的结果重建保留区。检查引导器最终传入的 chosen，移除原厂 rootwait、固定根分区及未经复核的 CMA 参数。
- [ ] 内置静态 arm64 BusyBox 和可执行的 /init，挂载 proc、sysfs、devtmpfs，启动控制台 shell。禁用磁盘自动挂载、自动修复和升级脚本。
- [ ] 将启动所需驱动编入内核，配置 CONFIG_INITRAMFS_SOURCE。生成 Image、模块、ARS2 DTB，反编译产物核对内存、兼容串和节点状态。
- [ ] 审查 dtbs_check 报告，区分已知的 W2 HDMI RX 警告与新增问题。确认 ARS2 关键节点无未解释的绑定错误。

**构建示例（待实施）**　在已打补丁的目标内核源码目录执行。需要先添加 ARS2 DTS 和 Makefile 条目、安装 arm64 交叉工具链和 dt-schema，准备含启动驱动与内置根文件系统的 `out/.config`。

```sh
set -eu
export ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-
make O=out olddefconfig
make O=out -j"$(nproc)" Image modules dtbs
make O=out dtbs_check
boot=out/arch/arm64/boot
dtb="$boot/dts/realtek/rtd1296-easepi-ars2.dtb"
dtc -I dtb -O dts -o out/ars2-built.dts "$dtb"
sha256sum out/.config "$boot/Image" "$dtb" > out/SHA256SUMS
```

## 阶段 3 · 从 RAM 启动并返回原厂系统

- [ ] 复核加载、搬移和运行区间没有冲突。用已确认的加载命令读入 Image 和 ARS2 DTB，不保存环境，不写 eMMC。
- [ ] 首次使用受限内存与 maxcpus=1，检查 earlycon、内核版本、板名、最终命令行和 /init。确认进入的是测试 shell。
- [ ] 检查 /proc/iomem 和启动保留日志，确保 RBUS、GIC、固件区未进入可分配 RAM。核实 SB2 同步已启用。
- [ ] 取消单核限制，确认 CPU online 为 0-3，定时器计数持续增长，温度可读。逐步恢复已确认可用的高端内存并做内存校验。
- [ ] 执行热重启和完全断电冷启动，分别确认原厂内核、配置、管理口及救援入口仍可用。保存两套串口日志。

**通过条件**　串口 shell、四核、内存边界和原厂回退全部通过。仅见到 Starting kernel 或单核 shell 时，仍停留在本阶段。

## 阶段 4 · 每次增加一类外设

- [ ] 在最小树基础上逐项启用对应节点和驱动。先验证风扇、温度变化、LED 与键值。确认重启和看门狗行为可控后才增加负载。
- [ ] 只读核对 eMMC 的 CID、容量、分区边界。固定只读区段重复读取 3 次并比较摘要，再单独测试 HS200。任何超时或摘要不一致立即停止。
- [ ] 两个 USB 口分别测试 USB 2.0 与 3.0 设备。用 lsusb -t 确认协商速率，反复插拔并校验测试文件。
- [ ] 在隔离网络逐口插拔，记录实体口、PHY ID、MAC 和接口名。用 ethtool 与 iperf3 验证千兆协商、双向收发和双口并发，检查 CRC 和丢包增量。
- [ ] 用两台端点经 ARS2 转发测试流量，分别记录软件路由和 NAT 的吞吐、CPU 占用与温度，对照原厂同条件数据。
- [ ] 断电接入非生产测试盘，常规 SATA 和 M.2 SATA 分别做单盘识别、只读校验，再做双盘冷启动。逐次记录链路速率、复位及 CRC 增量。
- [ ] 确认盘号后仅在测试盘的临时文件上做读写校验。联合运行双盘、双网口及内存负载 24 小时，完成 10 次冷启动和 10 次热重启。

**通过条件**　数据校验无差异，无新增 I/O 错误、CRC 错误、异常链路复位、内核崩溃或热失控。记录吞吐与温度实测值。没有预设业务性能门槛，依据原厂对照和实际用途决定是否接受。

## 阶段 5 · OpenWrt、iStoreOS 与持久化评审

按[发行版适配方案](distributions.md)先验证基础 OpenWrt，再集成 iStoreOS。

- [ ] 为目标 OpenWrt 分支新增 ARS2 设备配置，重建内核模块、根文件系统和网络默认映射。核对模块 ABI，避免沿用 4.9 的 kmod。
- [ ] 先用内存或外部介质验证用户态、管理口、防火墙、重启和配置恢复，明确 WAN 与 LAN 的物理对应。
- [ ] 比较原厂分区、固件表、镜像容量、签名要求与升级脚本。为每个拟写区域列出备份、恢复入口和验证方法。
- [ ] 在备用机或可恢复的测试介质上演练失败回退，复测救援与原厂启动。无法证明恢复路径有效时，维持临时启动方案。

**发布边界**　通过评审后再单独安排持久化写入。首轮不覆盖 FSBL、U-Boot、启动环境、固件表或两套救援区。保留最后可用的 Image、DTB、模块及其对应配置，回退时整组切换。

## 故障回退

| 触发条件 | 立即处理 | 恢复与复测 |
| --- | --- | --- |
| 跳转后无串口、反复复位 | 保存最后一行日志。停止重复加载，移除试验介质。 | 在无写入时断电回原厂。复核镜像格式、搬移地址、串口、DTB 和看门狗。 |
| 从核不上线或扩容后挂起 | 恢复上次可启动的低端内存和单核配置。 | 分别检查 0005/0006、RBUS no-map、GIC 和固件保留区，每次只改变一个条件。 |
| eMMC 超时、数据错误、网卡卡死或过热 | 立即停压，停止写入并安全卸载测试盘。过热时关机检查散热。 | 退回上一组镜像与 DTB。查 SB2、供电、时钟和 PHY，单设备复现后重跑联合测试。 |
| 主系统无法启动 | 断开 WAN。按[官方救援说明](https://doc.linkease.com/zh/guide/easepi-ars2/common.html)在断电时按住开机键再通电，红灯亮时松开。 | 绿灯常亮、红灯心跳后，电脑直连 LAN，以 DHCP 获取地址并访问 `http://192.168.100.1/`。先排查，再按备份和匹配的原厂包恢复。 |
| 救援入口也不可达 | 停止写入，保留串口记录，核对板型及厂商支持方式。 | [官方 USB 线刷](https://doc.linkease.com/zh/guide/easepi-ars2/usb_flash.html) 涉及底层写入，只作最后手段。先核对专用口、DDR 配置、固件与数据损失范围，未确认前不执行。 |

**每轮保存**　板号和芯片修订、源码提交、补丁系列、配置和产物摘要、加载区间、唯一变更、串口记录、测试数据、异常及回退结果。只公开脱敏摘要。MAC、序列号、网络配置、凭据、原始 FDT 和整盘镜像保留在本地。
