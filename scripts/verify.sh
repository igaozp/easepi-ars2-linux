#!/usr/bin/env bash
# Verify stock ARS2 DTB or preflight the W2 patch series in a disposable directory.
set -euo pipefail
export LC_ALL=C

if [[ $# -ne 2 || ( $1 != stock && $1 != w2 ) ]]; then
    echo "Usage: $0 {stock|w2} DIRECTORY_WITH_ARCHIVES" >&2
    exit 2
fi
inputs=$(cd -- "$2" && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"

# Verify the complete archives before unpacking or executing the SDK compiler.
if [[ $1 == stock ]]; then
    (cd "$inputs" && sha256sum -c - <<'EOF'
83e54b814b628bdae2a66ee0b8742fbe001c2ded84141037c2ddb43a91743571  istore.tar.gz
80ca09b6d5688ae3653856e15e62e739162c35f5346aa254d0f2c45af817772a  sdk.tar.xz
ffa26d14701eebf7a323aa66610c55ad04f88a4c325cea9668be8daf15bccb27  stock.img
EOF
    )
    tar -xOf "$inputs/stock.img" rtd-129x.dtb > stock.dtb
    tar -xzf "$inputs/istore.tar.gz" --wildcards '*/target/linux/realtek/dts-4.9/*'
    tar -xJf "$inputs/sdk.tar.xz" --wildcards '*/linux-4.9.282/include/*' \
        '*/linux-4.9.282/arch/arm/mach-rtd119x/include/mach/memory.h' \
        '*/linux-4.9.282/scripts/dtc/.dtc.bin'
    kernels=(openwrt-sdk-*/build_dir/*/*/linux-4.9.282)
    k=${kernels[0]}
    d=istoreos-17b7b13984/target/linux/realtek/dts-4.9
    cpp -nostdinc -I "$k/include" -I "$d" -undef -D__DTS__ \
        -x assembler-with-cpp "$d/ars2.dts" > ars2.pp
    "$k/scripts/dtc/.dtc.bin" -v
    "$k/scripts/dtc/.dtc.bin" -i "$d" -I dts -O dtb -o rebuilt.dtb ars2.pp
    sha256sum -c - <<'EOF'
cf15a3d24280ed0948022672786b894637dd60c1966d6b06b8160c4362b57b20  rebuilt.dtb
EOF
    cmp stock.dtb rebuilt.dtb
    echo "PASS: stock ARS2 r16974 DTB matches byte for byte."
    exit 0
fi

(cd "$inputs" && sha256sum -c - <<'EOF'
59e4a4492710120c2bbbb4308a230137d40e5c3addfda656ef443153f02c5db6  linux-7.4.tar.xz
8d2a7665c3841468f92f6fe2fcd2f8c69e4f7323262f98b5d33b46f0b36ac620  armbian.tar.gz
EOF
)
dtc -v
series=build-c52090081bfeaae051f6fdd409ad8cd813bb4ec3/patch/kernel/archive/realtek-rtd129x-7.3
tar -xzf "$inputs/armbian.tar.gz" --wildcards "$series/[0-9]*.patch"
tar -xJf "$inputs/linux-7.4.tar.xz"
cd "$series"
# Adapt just two context lines in the pinned 7.3 series, leaving driver logic intact.
sed -i 's/rsi\.o jump_label\.o$/jump_label.o/' 0018-*.patch
sed -i 's/data = devm_kzalloc(dev, sizeof(\*data), GFP_KERNEL);/data = devm_kzalloc_obj(dev, *data);/' 0023-*.patch
patches=("$PWD"/[0-9]*.patch)
[[ ${#patches[@]} == 60 ]] || { echo "Expected 60 numbered patches" >&2; exit 1; }
cd "$tmp/linux-7.4"
# Do not let git apply discover a parent checkout if TMPDIR is inside one.
export GIT_CEILING_DIRECTORIES="$tmp"
for patch in "${patches[@]}"; do
    echo "Applying ${patch##*/}"
    git apply --whitespace=nowarn "$patch"
done
d=arch/arm64/boot/dts/realtek
cpp -nostdinc -I include -I "$d" -undef -D__DTS__ -x assembler-with-cpp \
    "$d/rtd1296-bananapi-w2.dts" > ../w2.pp
dtc -I dts -O dtb -o ../w2.dtb ../w2.pp
sha256sum -c - <<'EOF'
1b0366552aa733d944d38b9816d47a07a86ef1b6bb6f802c2b88dfc1e1b98513  ../w2.dtb
EOF
echo "PASS: 60 patches applied to Linux 7.4 and BPI-W2 DTB verified. No kernel build or board test."
