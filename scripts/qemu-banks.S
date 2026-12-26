/* QEMU only. Pass the three-bank FDT in x0 without QEMU rewriting its RAM. */
	b	start
	.word	0
	.quad	0x200000, 0x1000, 0x0a	// arm64 Image offset, size, flags
	.org	56
	.ascii	"ARM\x64"
	.word	0
start:
	mov	x0, #0x02100000
	mov	x1, xzr
	mov	x2, xzr
	mov	x3, xzr
	mov	x4, #0x00400000
	br	x4
