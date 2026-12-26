#!/usr/bin/env python3
"""把课程里的那份 Linux 6.1.14 变成 8 MiB 的 G1 能启动的样子。不重新编译内核，只改三处：

  一 补上漏掉的一条 fence.i（cpu/sys/linux_fix.py）
  二 内核肚子里自带的根文件系统：按 files.txt 挑，换上我们自己的 init，填回原来的位置，多出来的地方写 0。
     BusyBox 的几十个名字原来是符号链接，每个在内存里要占一页（4 KiB）；改成硬链接，同一个文件多几个名字，不占地方
  三 设备树：拿 soc/linux/soc.dts 来改几个值（内存、时钟、串口、名字、启动参数），放到紧挨着内核的地方

    python3 -B sw/linux/linux.py --init build/init.elf --stub build/stub.bin -o build/linux.img

结果是一个映像，放在 flash 的 4 号位置：启动 ROM 装进内存的只有开头那一小段（stub.S），由它把内核和设备树搬到该去的地方。
  0x0000  映像的头和 stub          0x1000  “G1LX”、内核有多少个字、设备树有多少个字、校验和          0x1010  内核，后面跟着设备树
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for p in ("cpu/sys", "soc/linux", "soc/sw"):
    sys.path.insert(0, str(ROOT / p))
import dts  # noqa: E402
import image  # noqa: E402
import linux_fix  # noqa: E402
import pack  # noqa: E402

KERNEL = ROOT / ".tools/linux/6.1.14/Image"
RAM = 8 << 20
AT_TREE = 0x376000                  # 设备树放在哪里：内核连同它的 .bss 到 0x375750 为止，下一页就是
# 时钟和 38 400 波特除不尽。内核按 clock-frequency ÷ (16 × 波特率) 算分频系数，这个数让它正好得到 40，和启动 ROM 用的一样
TREE = [
    f"/memory@80000000:reg=<0 0x80000000 0 {RAM:#x}>",
    "/cpus:timebase-frequency=<12500000>",
    f"/soc/serial@10000000:clock-frequency=<{38400 * 16 * 40}>",
    '/:model="G1, the computer of the book"',
    '/chosen:bootargs="earlycon=uart8250,mmio,0x10000000 console=ttyS0,38400"',
]


def entries(data: bytes, at: int):
    """cpio（newc）里的一个个文件：（名字，13 个数，内容，下一个从哪里开始）"""
    start = at
    while True:
        f = [int(data[at + 6 + 8 * i:at + 14 + 8 * i], 16) for i in range(13)]
        name = data[at + 110:at + 110 + f[11] - 1].decode()
        body = start + (at - start + 110 + f[11] + 3 & ~3)
        at = start + (body - start + f[6] + 3 & ~3)
        yield name, f, data[body:body + f[6]], at
        if name == "TRAILER!!!":
            return


def wanted() -> tuple[set[str], dict[str, bytes]]:
    names, texts = set(), {}
    for line in (HERE / "files.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        if " = " in line:
            name, text = line.split(" = ", 1)
            texts[name] = text.replace("\\n", "\n").encode()
        else:
            names |= {n.rstrip("/") for n in line.split()}
    return names | set(texts), texts


def rootfs(kernel: bytearray, init: bytes) -> str:
    """换掉内核肚子里的根文件系统"""
    names, texts = wanted()
    start = kernel.find(b"070701")
    out, seen, pages, before = b"", set(), 0, 0
    files = list(entries(kernel, start))
    files.sort(key=lambda t: (t[0] == "TRAILER!!!", t[0] not in ("bin", "bin/busybox"), t[3]))       # BusyBox 要排在它的链接前面
    end = max(t[3] for t in files)
    for name, f, body, _ in files:
        before += 1
        if name == "TRAILER!!!":
            missing = names - seen
            if missing:
                raise SystemExit("files.txt 里有、内核里没有：" + " ".join(sorted(missing)))
        elif name not in names:
            continue
        seen.add(name)
        body = init if name == "init" else texts.get(name, body)
        if name == "init":
            f[1] = 0o100755
        if name == "bin/busybox":
            f[4], busybox = 2, f            # 链接数大于 1：内核记住它的编号，后面编号相同的就是它的另一个名字
        elif f[1] >> 12 == 0o12 and body.endswith(b"busybox"):
            f, body = list(busybox), b""
        f[6], f[11] = len(body), len(name) + 1
        out += b"070701" + b"".join(b"%08X" % v for v in f) + name.encode() + b"\0"
        out += bytes(-len(out) % 4) + body
        out += bytes(-len(out) % 4)
        pages += (len(body) + 4095) // 4096
    if len(out) > end - start:
        raise SystemExit(f"新的根文件系统有 {len(out)} 个字节，放不进原来的 {end - start}")
    kernel[start:end] = out + bytes(end - start - len(out))
    return f"根文件系统：{before - 1} 个文件留下 {len(seen) - 1} 个，在内存里占 {pages * 4} KiB"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--init", type=Path, required=True)
    ap.add_argument("--stub", type=Path)
    ap.add_argument("--kernel", type=Path, default=KERNEL)
    ap.add_argument("-o", type=Path)
    ap.add_argument("--flat", type=Path, help="另写一份裸的内存内容（内核在 0，设备树在它后面），给指令集模拟器用")
    a = ap.parse_args()
    kernel = bytearray(a.kernel.read_bytes())
    linux_fix.fix(kernel)
    print(rootfs(kernel, pack.flat(a.init, 4096)))
    kernel += bytes(-len(kernel) % 4)
    source, kept = (ROOT / "soc/linux/soc.dts").read_text(encoding="utf-8"), "/memreserve/ 0x80380000 0x10000;"
    if kept not in source:
        raise SystemExit("soc.dts 变了：找不到 " + kept)
    tree = dts.build(source.replace(kept, f"/memreserve/ {0x80000000 + AT_TREE:#x} 0x1000;"), "soc.dts", TREE)
    tree += bytes(-len(tree) % 4)
    if a.flat:
        a.flat.write_bytes(kernel + bytes(AT_TREE - len(kernel)) + tree)
    if a.o:
        payload = bytes(kernel) + tree
        words = struct.unpack(f"<{len(payload) // 4}I", payload)
        stub = image.image(a.stub.read_bytes())
        if len(stub) > 0x1000:
            raise SystemExit("stub 太大")
        head = struct.pack("<4s3I", b"G1LX", len(kernel) // 4, len(tree) // 4, image.checksum(list(words)))
        a.o.write_bytes(stub + b"\xff" * (0x1000 - len(stub)) + head + payload)
        print(f"{a.o}：内核 {len(kernel)} 个字节，设备树 {len(tree)} 个字节")
    return 0


if __name__ == "__main__":
    sys.exit(main())
