#!/usr/bin/env bash
# Build two RAM-only kernels in a new Linux directory. No device access.
set -euo pipefail
export LC_ALL=C TZ=UTC
if [[ $# != 2 ]]; then
    echo "Usage: $0 DIRECTORY_WITH_ARCHIVES NEW_BUILD_DIRECTORY" >&2
    exit 2
fi
k=$(cd "$(dirname "$0")/../kernel/6.18" && pwd -P)
inputs=$(cd "$1" && pwd -P)
work=$(realpath -m -- "$2")
if [[ $work == *[[:space:]]* || $k == *[[:space:]]* ]]; then
    echo "Kbuild requires paths without whitespace" >&2
    exit 2
fi
(cd "$inputs" && sha256sum -c - <<'EOF'
f410638061a165c12f42ab871d2f3fcd525515359b5faeee80969cff84524df9  linux-6.18.55.tar.xz
3a4b2a334d7edc17887c1343b430b26826c6e3258f075820eab24606b65018e6  w2.tar.gz
3311dff32e746499f4df0d5df04d7eb396382d7e108bb9250e7b519b837043a4  busybox-1.37.0.tar.bz2
EOF
)
mkdir -- "$work"
cd "$work"
tar -xf "$inputs/linux-6.18.55.tar.xz"
tar -xf "$inputs/w2.tar.gz"
tar -xf "$inputs/busybox-1.37.0.tar.bz2"
w="$work/BPI-W2-linux-70178c17b2f7591b38190755da2aa2f185fb90ec"
src="$work/linux-6.18.55"
obj="$work/obj"
out="$work/out"
mkdir "$obj" "$out"

export GIT_CEILING_DIRECTORIES="$work"
export ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- LOCALVERSION=""
export KBUILD_BUILD_USER=easepi KBUILD_BUILD_HOST=builder KBUILD_BUILD_VERSION=1
export SOURCE_DATE_EPOCH=1791025121
export KBUILD_BUILD_TIMESTAMP="2026-10-03 10:58:41 +0000"
jobs=${JOBS:-$(nproc)}
aarch64-linux-gnu-gcc --version
cd "$src"
# 0014 needs the Kconfig/Makefile context from 0007. SD stays disabled.
for p in "$w"/kernel/patches/{0003,0004,0005,0006,0007,0008,0009,0010,0014,0015,0018,0019,0020,0022}-*.patch; do
    echo "Applying ${p##*/}"
    git apply "$p"
done
s="$w/kernel/src"
cp "$k/rtd1296-easepi-ars2.dts" arch/arm64/boot/dts/realtek/
cp "$s"/irq-rtd129x.c drivers/irqchip/
cp "$s"/{sdmmc,emmc}-rtd129x.c drivers/mmc/host/
cp "$s"/{r8169soc,rtd1295-hwnat}.c drivers/net/ethernet/realtek/
cp "$s"/clk-rtd129x-crt.c drivers/clk/
cp "$s"/rtd129x-thermal.c drivers/thermal/
cp "$s"/rtd129x-sb2-sync.c arch/arm64/kernel/
cp "$s"/realtek,rtd1295-irq-mux.yaml Documentation/devicetree/bindings/interrupt-controller/
cp "$s"/phy-rtd1295-sata.c drivers/phy/realtek/
cp -r "$w"/dts/bindings/{net,phy} Documentation/devicetree/bindings/
cp -r "$k/bindings/." Documentation/devicetree/bindings/
git apply "$k/ars2.patch"

check_config() {
    while read -r line; do
        [[ $line == CONFIG_* || $line == '# CONFIG_'* ]] || continue
        grep -Fqx -- "$line" .config || { echo "Missing setting: $line" >&2; exit 1; }
    done < "$1"
}

cd "$work/busybox-1.37.0"
make allnoconfig > "$work/busybox-config.log"
"$src/scripts/kconfig/merge_config.sh" -m .config "$k/busybox.config" >> "$work/busybox-config.log"
make oldconfig </dev/null >> "$work/busybox-config.log"
check_config "$k/busybox.config"
make -j"$jobs"
cp .config "$out/busybox.config"
cp busybox "$k/initramfs.list" "$obj/"
cp "$k/init" "$obj/ram-init"

cd "$obj"
make -C "$src" O="$obj" KCONFIG_ALLCONFIG="$k/ars2.config" alldefconfig
check_config "$k/ars2.config"
dtb=realtek/rtd1296-easepi-ars2.dtb
make -j"$jobs" Image modules "$dtb"
cp arch/arm64/boot/{Image,dts/"$dtb"} .config modules.order Module.symvers "$out/"
make modules_install INSTALL_MOD_PATH="$work/stage"
tar -C "$work/stage" --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 \
    --exclude='lib/modules/*/build' -czf "$out/modules.tar.gz" lib

# maxcpus=1 still invokes spin-table cpu_prepare on arm64.
sed -i '/^CONFIG_CMDLINE=/s/maxcpus=0/maxcpus=4/' .config
make olddefconfig
grep -q '^CONFIG_CMDLINE=".*maxcpus=4"' .config
make -j"$jobs" Image
cp arch/arm64/boot/Image "$out/Image-smp"
cp .config "$out/config-smp"
cd "$out"
sha256sum .config Image Image-smp config-smp busybox.config *.dtb modules.order \
    modules.tar.gz Module.symvers > SHA256SUMS
echo "RAM test files: $out"
