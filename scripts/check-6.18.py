#!/usr/bin/env python3
"""Check the ARS2 DTB, boot both Images and exercise the firmware reservations."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tarfile


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def reservations(dtb):
    blob = dtb.read_bytes()
    check(len(blob) >= 40, f"Short DTB: {dtb}")
    magic, size, tree, _, pos = struct.unpack_from(">5I", blob)
    check(magic == 0xd00dfeed and 40 <= pos < tree <= size <= len(blob) and pos % 8 == 0,
          f"Invalid DTB header: {dtb}")
    regions = []
    while pos + 16 <= tree:
        start, length = struct.unpack_from(">QQ", blob, pos)
        if not start and not length:
            return regions
        check(length > 0 and start + length <= 1 << 64, f"Invalid reservation at {pos:#x}")
        regions.append((start, start + length))
        pos += 16
    raise SystemExit(f"Unterminated DTB reservation table: {dtb}")


def check_covered(start, stop, regions, label):
    for a, b in sorted(regions):
        if a <= start:
            start = max(start, b)
    check(start >= stop, f"Unprotected {label} at {start:#x}")


def check_stock(dtb, limit, reserved):
    def get(*args):
        return subprocess.check_output(["fdtget", *args], text=True).strip()

    check(get("-t", "s", dtb, "/", "model") == "ARS2", "Expected a stock ARS2 FDT")
    live = reservations(dtb)
    check(live, "Need the raw FDT with its firmware reservation table")
    ranges = []
    for key in ("#address-cells", "#size-cells"):
        check(get("-t", "x", dtb, "/reserved-memory", key) == "1", "Unexpected cell width")
    for name in get("-l", dtb, "/reserved-memory").splitlines():
        cells = get("-t", "x", dtb, "/reserved-memory/" + name, "reg").split()
        check(cells and len(cells) % 2 == 0, f"Invalid reserved-memory reg: {name}")
        for i in range(0, len(cells), 2):
            base, length = (int(s, 16) for s in cells[i:i + 2])
            check(length > 0, f"Empty reserved-memory reg: {name}")
            ranges.append((base, base + length))

    # Assume the bootloader expands memory/reg. Rely only on chosen and the header.
    low, size = (int(s, 16) for s in limit.split())
    for start, stop in live + ranges:
        check_covered(max(low, start), min(low + size, stop), reserved, "stock memory")
    print(f"PASS: stock FDT, {len(live)} header reservations and {len(ranges)} reserved ranges")


def check_dtb(work, dtb):
    obj = work / "obj"
    schema = obj / "Documentation/devicetree/bindings/processed-schema.json"
    subprocess.run(["make", "-C", obj, "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-",
                    "CHECK_DTBS=1", "realtek/" + dtb.name], check=True)
    result = subprocess.run(["dt-validate", "-m", "-s", schema, dtb], check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    check(not result.stdout.strip(), result.stdout)

    def prop(node, key, kind="x"):
        return subprocess.check_output(["fdtget", "-t", kind, dtb, node, key], text=True).strip()

    check(prop("/", "compatible", "s") == "linkease,easepi-ars2 realtek,rtd1296", "Wrong board")
    banks = prop("/memory@100000", "reg")
    check(banks == "100000 1a00000 20000000 10000000 30900000 f700000",
          "Unexpected RAM banks")
    limit = prop("/chosen", "linux,usable-memory-range")
    check(limit == "100000 3ff00000", "Missing low RAM limit")
    # The SoC include also supplies reservations in the FDT header.
    check(dtb.read_bytes() == (obj / "arch/arm64/boot/dts/realtek" / dtb.name).read_bytes(),
          "Stale DTB")
    reserved = reservations(dtb)
    for interval in [(0, 0x1f000), (0x1f000, 0x100000), (0x1b00000, 0x1fbe000),
                     (0x1fbe000, 0x20000000), (0x30000000, 0x30900000)]:
        check(interval in reserved, f"Lost firmware reservation {interval}")
    nomap = {"rpc@1f000": "1f000 1000", "rpc@1ffe000": "1ffe000 4000",
             "tee@10100000": "10100000 f00000", "rbus@98000000": "98000000 200000"}
    for region, reg in nomap.items():
        node = "/reserved-memory/" + region
        check(prop(node, "reg") == reg and not prop(node, "no-map"), node)
    check(prop("/chosen", "stdout-path", "s") == "serial0:115200n8", "Wrong console")
    uart = prop("/aliases", "serial0", "s")
    check(uart.endswith("/syscon@7000/serial@800") and prop(uart, "status", "s") == "okay",
          "UART0 unavailable")
    check(prop(uart, "reg") == "800 400" and prop(uart, "interrupts") == "2" and
          prop(uart, "reg-shift") == "2" and prop(uart, "reg-io-width") == "4" and
          int(prop(uart, "clock-frequency"), 16) == 27000000, "Wrong UART configuration")
    for i in range(4):
        cpu = f"/cpus/cpu@{i}"
        check(prop(cpu, "enable-method", "s") == "spin-table" and
              prop(cpu, "cpu-release-addr") == "0 9801aa44", cpu)
    print("PASS: ARS2 DTB, bindings, RAM limits, UART0 and CPU release addresses")
    return limit, reserved, nomap, banks


def memory_tests(work, limit, reserved, nomap, banks):
    # Versal starts RAM at zero. Keep its GIC, PL011 and PSCI, never enable RTD MMIO.
    dtb = work / "obj/qemu-memory.dtb"
    subprocess.run(["qemu-system-aarch64", "-machine", f"xlnx-versal-virt,dumpdtb={dtb}",
                    "-display", "none", "-nic", "none", "-m", "2G", "-kernel", work / "out/Image"],
                   check=True, timeout=30)
    vm = subprocess.check_output(["dtc", "-q", "-I", "dtb", "-O", "dts", dtb], text=True)
    header = "".join(f"/memreserve/ {start:#x} {end-start:#x};\n" for start, end in reserved)
    vm = vm.replace("/dts-v1/;", "/dts-v1/;\n" + header, 1)

    def cells(reg):
        return " ".join("0 0x" + word for word in reg.split())

    nodes = "".join(f"{key} {{ reg = <{cells(value)}>; no-map; }};\n" for key, value in nomap.items())
    vm += f"""
/ {{
    compatible = "xlnx-versal-virt", "linkease,easepi-ars2";
    chosen {{
        linux,usable-memory-range = <{cells(limit)}>;
        linux,stdout-path = "/serial0@98007800";
        linux,initrd-start = <0x02200000>;
        linux,initrd-end = <0x02600000>;
    }};
    reserved-memory {{
        #address-cells = <2>; #size-cells = <2>; ranges;
        {nodes}
    }};
}};
"""
    def run(tree, target, shim=None):
        subprocess.run(["dtc", "-q", "-I", "dts", "-O", "dtb", "-o", target], input=tree,
                       text=True, check=True)
        boot(work / "out/Image", "0", target, shim)

    run(vm, dtb)
    # The normal -dtb path replaces memory/reg with all 2 GiB of virtual RAM.
    shim = work / "obj/qemu-banks"
    obj = shim.with_suffix(".o")
    subprocess.run(["aarch64-linux-gnu-as", "-o", obj, Path(__file__).with_name("qemu-banks.S")],
                   check=True)
    subprocess.run(["aarch64-linux-gnu-objcopy", "-O", "binary", obj, shim], check=True)
    run(vm + f"""
/ {{
    /delete-node/ memory@0;
    memory@100000 {{ device_type = "memory"; reg = <{cells(banks)}>; }};
}};
""", shim.with_suffix(".dtb"), shim)


def boot(image, cpus, memory_dtb=None, shim=None):
    with image.open("rb") as f:
        offset, size, magic = struct.unpack("<8xQQ32x4s4x", f.read(64))
    # Compare relative offsets only. Neither DRAM bank 0 nor the load address is known yet.
    check(magic == b"ARM\x64" and offset == 0x400000 and
          image.stat().st_size <= size <= 0x107e000 - offset, f"Bad Image header: {image}")
    print(f"{image.name}: text_offset={offset:#x}, image_size={size:#x}", flush=True)

    suffix = "-banks" if shim else "-memory" if memory_dtb else ""
    log = image.parent / f"{image.name}{suffix}.log"
    # The stock root argument must be ignored. QEMU supplies its own PL011/PSCI DTB.
    args = ["timeout", "90", "qemu-system-aarch64", "-nic", "none", "-display", "none",
            "-serial", "stdio", "-no-reboot", "-kernel", shim or image,
            "-append", "root=/dev/mmcblk0p1 rootwait cma=256M@0x20000000"]
    commands = b"cat /proc/mounts; cat /proc/cmdline; "
    if memory_dtb:
        args += ["-machine", "xlnx-versal-virt", "-m", "2G"]
        if shim:
            args += ["-device", f"loader,file={image},addr=0x400000,force-raw=on",
                     "-device", f"loader,file={memory_dtb},addr=0x02100000,force-raw=on"]
        else:
            args += ["-dtb", memory_dtb]
        commands += b"test -f /proc/device-tree/chosen/linux,initrd-start && echo initrd-present; cat /proc/iomem; "
    else:
        args += ["-machine", "virt,gic-version=2", "-cpu", "cortex-a53", "-smp", "4", "-m", "1G"]
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as vm, log.open("wb") as stream:
        output = bytearray()
        while chunk := os.read(vm.stdout.fileno(), 4096):
            stream.write(chunk)
            output.extend(chunk)
            if not vm.stdin.closed and output.endswith(b"# "):
                vm.stdin.write(commands + b"reboot -f\n")
                vm.stdin.close()
        check(vm.wait() == 0, f"QEMU failed or timed out, see {log}")
    lines = log.read_text(errors="replace").splitlines()
    check(f"Online CPUs: {cpus}" in lines and "EasePi ARS2 RAM test" in lines, log)
    limit = 0 if cpus == "0" else 4
    check(f"earlycon loglevel=8 mem=1G maxcpus={limit}" in lines, log)
    check(any("6.18.55-ars2" in line for line in lines), log)
    check(any("reboot: Restarting system" in line for line in lines), log)
    for error in ("rootwait", "Kernel panic", "console [tty0]", "failed to reserve memory",
                  "Freeing initrd memory", "WARNING: CPU:"):
        check(not any(error in line for line in lines), f"{error}, see {log}")
    for path in ("/proc", "/sys", "/dev"):
        check(any(f" {path} " in line for line in lines), f"Missing {path} mount, see {log}")
    if not memory_dtb:
        print(f"PASS: QEMU virt, CPUs {cpus}, initramfs, shell and reboot")
        return

    check("initrd-present" in lines, f"Missing initrd test property, see {log}")
    ram = [line.split()[0] for line in lines if line.endswith(" : System RAM")]
    if shim:
        check(ram == ["00100000-01afffff", "20000000-2fffffff", "30900000-3fffffff"], log)
        print("PASS: QEMU three ARS2 RAM banks, 529 MiB, shell and reboot")
        return

    protected = []
    for line in lines:
        if line.endswith(" : reserved"):
            a, b = (int(s, 16) for s in line.split()[0].split("-"))
            protected.append((a, b + 1))
    check_covered(0x1b00000, 0x20000000, protected, f"firmware in {log}")
    check_covered(0x30000000, 0x30900000, protected, f"boot logo in {log}")
    check(ram and ram[0].startswith("00100000-") and ram[-1].endswith("-3fffffff"), log)
    print("PASS: QEMU zero-based RAM, firmware and boot logo protected, external initrd ignored")


if __name__ == "__main__":
    check(len(sys.argv) in (2, 3), f"Usage: {sys.argv[0]} BUILD_DIRECTORY [STOCK_LIVE_DTB]")
    work = Path(sys.argv[1]).resolve()
    out = work / "out"
    subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=out, check=True)
    memory = check_dtb(work, out / "rtd1296-easepi-ars2.dtb")
    if len(sys.argv) == 3:
        check_stock(Path(sys.argv[2]).resolve(), memory[0], memory[1])
    for image, config in (("Image", ".config"), ("Image-smp", "config-smp")):
        extract = work / "linux-6.18.55/scripts/extract-ikconfig"
        check(subprocess.check_output([extract, out / image]) == (out / config).read_bytes(),
              f"{image} does not match {config}")
    symbols = {line.split()[-1] for line in (work / "obj/System.map").read_text().splitlines()}
    for symbol in ("dw8250_probe", "rtd119x_wdt_restart", "smp_spin_table_cpu_prepare",
                   "rtd_sb2_sync_init", "rtd129x_thermal_probe", "rtd129x_crt_clk_probe",
                   "rtd1295_iso_irq_mux_init", "rtd1295_misc_irq_mux_init"):
        check(symbol in symbols, f"Missing built-in driver: {symbol}")
    order = (out / "modules.order").read_text().splitlines()
    expected = [f"lib/modules/6.18.55-ars2/kernel/{Path(obj).with_suffix('.ko')}" for obj in order]
    with tarfile.open(out / "modules.tar.gz") as modules:
        files = [m for m in modules if m.name.endswith(".ko")]
        check(sorted(m.name for m in files) == sorted(expected), "Module paths differ from modules.order")
        for m in files:
            check(m.isfile() and b"vermagic=6.18.55-ars2 SMP mod_unload aarch64" in
                  modules.extractfile(m).read(), f"Bad module or vermagic: {m.name}")
    names = {Path(m.name).name for m in files}
    for driver in ("gpio-rtd", "gpio-fan", "r8169soc", "rtd1295-hwnat", "emmc-rtd129x",
                   "dwc3-rtk", "phy-rtk-usb2", "phy-rtk-usb3", "phy-rtd1295-sata", "ahci_platform"):
        check(driver + ".ko" in names, f"Missing module: {driver}")
    print(f"PASS: {len(names)} kernel modules packaged")
    boot(out / "Image", "0")
    boot(out / "Image-smp", "0-3")
    memory_tests(work, *memory)
