#!/usr/bin/env bash
# Save the running stock kernel's view on the workstation, never on the board.
set -euo pipefail
umask 077
: "${ARS2_HOST:?Set ARS2_HOST to the stock SSH destination, e.g. root@192.168.1.1}"
cd "$(dirname "$0")/.."
mkdir -p private
dir=$(mktemp -d private/ars2-stock.XXXXXXXX)
echo "Private capture: $dir"
cd "$dir"

ssh -T -- "$ARS2_HOST" 'set -e
uname -a
cat /etc/openwrt_release
for f in cmdline iomem partitions interrupts; do
    echo "=== /proc/$f ==="
    cat "/proc/$f"
done
echo "=== dmesg ==="
dmesg' > stock.log

if ssh -T -- "$ARS2_HOST" 'test -r /sys/firmware/fdt'; then
    ssh -T -- "$ARS2_HOST" 'cat /sys/firmware/fdt' > live.dtb
    dtc -I dtb -O dts -o live.dts live.dtb
else
    rc=$?
    [[ $rc == 1 ]] || exit "$rc"
    ssh -T -- "$ARS2_HOST" 'cd /sys/firmware/devicetree/base && tar cf - .' > live-tree.tar
    tar tf live-tree.tar > /dev/null
    echo "No raw FDT. The directory capture lacks the memreserve table." >&2
fi
sha256sum stock.log live* > SHA256SUMS
