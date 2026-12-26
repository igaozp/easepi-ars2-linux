# EasePi ARS2 Linux

在 EasePi ARS2（Realtek RTD1296）上移植新版 Linux，先保留原厂引导和救援路径，再验证双千兆、双 SATA、USB 和 eMMC，最终支持 OpenWrt 与 iStoreOS。

**Linux 6.18.55 的 ARS2 临时启动镜像已通过离线检查，尚未在 ARS2 上启动。** 已通过 SSH 读取原厂系统，按[运行时设备树](docs/hardware.md)补回 9 MiB 开机画面保留区。下一步要核对串口冷启动日志、U-Boot 和恢复路径，再尝试从 RAM 启动。仓库没有可刷固件。

## 已经验证了什么

| 对象 | 结果 | 边界 |
| --- | --- | --- |
| ARS2 原厂 r16974 · Linux 4.9.282+ | 从 iStoreOS 源码和官方 SDK 复编主 DTB，49,086 字节，与安装包逐字节一致。实机 RTD1296 B01 的运行时 FDT 为 53,248 字节，保留项从 13 条增至 18 条 | 已核对原厂系统，仍需串口确认引导器行为 |
| ARS2 · Linux 6.18.55 | 专用 DTB 通过绑定及实机保留区检查，单核、四核镜像在 QEMU 进入 BusyBox 串口 shell 并重启，另编出 48 个模块 | 测试树在低 1 GiB 中仅声明 529 MiB，未启用磁盘、USB 和网口 |
| BPI-W2 · Linux 6.18.55 | 22 个补丁全量构建，得到 Image、DTB 和 1,422 个模块，DTB 摘要与参考项目一致 | 2 GiB W2 的板级树不能直接给 4 GB ARS2 使用 |
| BPI-W2 · Linux 7.4 | 修正两处上下文后，60 个编号补丁在完整源码上应用成功，W2 DTB 摘要匹配 | 留有 HDMI RX 单元地址警告，未验证 C 驱动、Image 和模块 |

建议以 **6.18 LTS** 作为长期维护候选，固定 6.18.55 复现 W2 参考实现，同时用 **7.4** 评估向新版内核迁移的成本。两个版本独立构建。生产版本取决于实机回归及目标发行版支持。

## 从哪里开始

- [构建并验证 ARS2 Linux 6.18.55](docs/linux-6.18.md) · 工具、源码、构建命令、QEMU 测试与实机前置条件。
- [原厂主树与 W2 7.4 补丁验证](docs/verification.md) · 归档下载命令、工具版本、预期摘要和已知警告。
- [内核升级路线图](docs/roadmap.md) · 电脑直连、保留 Wi-Fi 上网、只读采集、临时启动、外设测试和故障回退。
- [板级差异与引导分析](docs/hardware.md) · 查阅内存边界、SB2、SMP、PHY、GPIO 和驱动风险。
- [OpenWrt 与 iStoreOS 集成](docs/distributions.md) · 确定 target、模块、网络默认配置、应用和升级策略。
- [源码与硬件资料索引](docs/sources.md) · 原始 DTS、BSP、U-Boot、SDK、寄存器文档及仍缺少的资料。

准备好 [6.18.55 构建输入](docs/linux-6.18.md)后，在 Linux 或 WSL 的仓库根目录执行。脚本创建新的构建目录，产物保存在目录下的 `out/`。

```bash
bash scripts/build-6.18.sh downloads "$HOME/ars2-6.18.55"
python3 scripts/check-6.18.py "$HOME/ars2-6.18.55"
```

## 上板前注意

原厂内核加载目标 `0x03000000` 落在主设备树声明的保留区内。先核实引导器搬移和运行时占用，再选择测试地址。首轮不写 eMMC，不修改持久环境，不套用 W2 的硬盘供电 GPIO 或网口电压配置。

仓库只跟踪板级源码、补丁、配置、脚本、文档和对照数据。请勿提交原机备份、未脱敏日志、设备标识或第三方专有固件。
