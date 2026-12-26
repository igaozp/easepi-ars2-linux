# 离线验证

ARS2 的 Linux 6.18.55 内核有[独立构建与 QEMU 验证步骤](linux-6.18.md)。本文中的 `w2` 命令只检查 Linux 7.4 的补丁和 DTB。

在仓库根目录执行。两个任务互相独立。需要 Bash、GNU tar、xz、cpp、coreutils、diffutils、GNU sed 和 curl。脚本只读取已下载的归档，先校验 SHA-256，再在临时目录解包。退出时清理临时产物。不会连接 ARS2 或写入设备。

## ARS2 原厂主树

需要 x86-64 Linux。脚本使用官方 SDK 内的 DTC 1.4.1-g53bf130b，建议在普通用户的独立构建环境执行。下载约 227 MiB。

```bash
mkdir -p downloads
base=https://fw.koolcenter.com/iStoreOS/ars2
curl -fL --retry 3 -o downloads/stock.img "$base/openwrt-21.02.3-r16974-17b7b13984-realtek-rtd129x-ars2-squashfs.install.img"
curl -fL --retry 3 -o downloads/sdk.tar.xz "$base/openwrt-sdk-21.02.3-realtek-rtd129x_gcc-7.5.0_musl.Linux-x86_64.tar.xz"
curl -fL --retry 3 -o downloads/istore.tar.gz https://codeload.github.com/istoreos/istoreos/tar.gz/17b7b13984
bash scripts/verify.sh stock downloads
```

从原厂安装包提取 `rtd-129x.dtb`。使用 [iStoreOS 源码](sources.md) 的板级树、SDK 的内核头文件和 dt-bindings 重新构建，再做摘要与逐字节校验。

- 结果为 49,086 字节，SHA-256 为 `cf15a3d24280ed0948022672786b894637dd60c1966d6b06b8160c4362b57b20`。
- [实机对照](hardware.md)另行核对了运行时 FDT 中保留表、网口、`resume-entry-addr` 和 `chosen` 的变化。逐字节一致仅指复编主树与安装包内的主树。

## BPI-W2 的 Linux 7.4 补丁预检

另需 Git 和 dtc 1.7.2。下载约 230 MiB，临时目录建议留出 3 GiB 以上空间。可通过 `TMPDIR` 选择绝对路径。

```bash
mkdir -p downloads
curl -fL --retry 3 -o downloads/linux-7.4.tar.xz https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.4.tar.xz
curl -fL --retry 3 -o downloads/armbian.tar.gz https://codeload.github.com/armbian/build/tar.gz/c52090081bfeaae051f6fdd409ad8cd813bb4ec3
bash scripts/verify.sh w2 downloads
```

[Linux 发布校验表](https://cdn.kernel.org/pub/linux/kernel/v7.x/sha256sums.asc) · [Armbian 7.3 系列](https://github.com/armbian/build/tree/c52090081bfeaae051f6fdd409ad8cd813bb4ec3/patch/kernel/archive/realtek-rtd129x-7.3)

原始系列首次试贴有 57 项通过。0018 的 arm64 Makefile 上下文多出 `rsi.o`，0023 的 GPIO 分配接口已换成 `devm_kzalloc_obj`，0031 又依赖 0018 新建的文件。[验证脚本](../scripts/verify.sh) 在临时副本中更新前两处上下文，按文件名依次试贴到完整 7.4 源码。

- 60/60 通过，包含部分 RTD1395 共用补丁，没有应用 Armbian 未编号补丁或构建框架的其他处理。
- W2 DTB 为 17,246 字节，SHA-256 为 `1b0366552aa733d944d38b9816d47a07a86ef1b6bb6f802c2b88dfc1e1b98513`。
- 已知警告为 `hdmirx@34000` 的节点单元地址与期望值 `37000` 不符。尚未处理。
- 7.4 预检到 W2 设备树为止。该版本尚未构建 C 驱动、Image、模块或 ARS2 DTB。

[脚本内的摘要](../scripts/verify.sh) 对应以上精确下载地址。GitHub 重新打包或切换长短提交 ID 可能改变归档摘要。若校验失败，先检查文件是否完整、归档提交与内容差异，避免直接跳过校验。
