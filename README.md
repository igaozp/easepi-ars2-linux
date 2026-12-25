# EasePi ARS2 Linux

在 EasePi ARS2（Realtek RTD1296）上移植新版 Linux，先保留原厂引导和救援路径，再验证双千兆、双 SATA、USB 和 eMMC，最终支持 OpenWrt 与 iStoreOS。

**当前处于离线验证阶段。仓库没有可刷固件，尚未在 ARS2 上启动新版内核。** 首个上板目标是从 RAM 进入串口 shell，确认四核在线、内存保留区正确，并能重启返回原厂系统。

## 已经验证了什么

| 对象 | 结果 | 边界 |
| --- | --- | --- |
| ARS2 原厂 r16974 · Linux 4.9.282+ | 从 iStoreOS 源码和官方 SDK 复编主 DTB，49,086 字节，与安装包逐字节一致 | 运行时 FDT 仍须采集 |
| BPI-W2 · Linux 6.18.55 | 对照了同芯片开发板的设备树及驱动，整理了控制器、SATA 和 CPU 电压差异 | 2 GiB W2 的板级树不能直接给 4 GB ARS2 使用 |
| BPI-W2 · Linux 7.4 | 修正两处上下文后，60 个编号补丁在完整源码上应用成功，W2 DTB 摘要匹配 | 留有 HDMI RX 单元地址警告，未验证 C 驱动、Image 和模块 |

建议以 **6.18 LTS** 作为长期维护候选，固定 6.18.55 复现 W2 参考实现，同时用 **7.4** 评估向新版内核迁移的成本。两个版本独立构建。生产版本取决于实机回归及目标发行版支持。

## 从哪里开始

- [复现两项离线验证](docs/verification.md) · 包含归档下载命令、工具版本、预期摘要和已知警告。
- [内核升级路线图](docs/roadmap.md) · 先并行完成原机基线采集与主机编译，再进入临时启动、外设测试和故障回退。
- [板级差异与引导分析](docs/hardware.md) · 查阅内存边界、SB2、SMP、PHY、GPIO 和驱动风险。
- [OpenWrt 与 iStoreOS 集成](docs/distributions.md) · 确定 target、模块、网络默认配置、应用和升级策略。
- [源码与硬件资料索引](docs/sources.md) · 原始 DTS、BSP、U-Boot、SDK、寄存器文档及仍缺少的资料。

准备好[验证输入](docs/verification.md)后，可在仓库根目录分别运行以下命令。脚本在临时目录工作，不连接设备。

```bash
bash scripts/verify.sh stock downloads
bash scripts/verify.sh w2 downloads
```

## 上板前注意

原厂内核加载目标 `0x03000000` 落在主设备树声明的保留区内。先核实引导器搬移和运行时占用，再选择测试地址。首轮不写 eMMC，不修改持久环境，不套用 W2 的硬盘供电 GPIO 或网口电压配置。

本仓库仅保存项目文档、对照数据和验证脚本。请勿提交原机备份、未脱敏日志、设备标识或第三方专有固件。
