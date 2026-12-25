#!/usr/bin/env python3
"""setup_linux —— 下载一份现成的 Linux 内核（RV32，没有 MMU），用来检验模拟器和处理器能不能跑真正的操作系统。

    python3 tools/setup_linux.py                下载、校验、解开（1.4 MB，放进 .tools/linux/）
    python3 tools/setup_linux.py --boot         在指令集模拟器 iss 上启动它，登录，执行几条命令，关机；检查输出
    python3 tools/setup_linux.py --console      启动以后把终端交给你（用户名 root，没有密码；先按 Ctrl-A 再按 x 退出）
      --kernel 6.1.14 | 6.8-rc1                 换一个版本（默认 6.1.14）
      --ram 64M  --no-plic                      内存大小；串口不接中断，内核改用定时轮询
      --stats                                   统计内核用到了哪些指令、CSR 和 trap
    python3 tools/setup_linux.py --flat linux.bin             给 RTL 用：内核、设备树和四条启动指令拼成一个文件（.hex 也行）
      --timebase 10000000  --bootargs "…"       定时器每秒走多少下；内核的启动参数

内核是 mini-rv32ima 项目（github.com/cnlohr/mini-rv32ima，作者 Charles Lohr）编译好发布的，里面自带一个很小的根文件系统
（Buildroot + BusyBox）。Linux 内核的许可证是 GPL-2.0，BusyBox 也是，所以这里只负责下载，不把它放进课程的源代码里。
内核放在 RAM 的起点 0x8000_0000，从第一个字节开始执行；a0 = 0（hart 的编号），a1 指向设备树（由 rv_dtb.py 生成）。
处理器复位以后寄存器里什么都没有，所以 --flat 在内核后面（0x8040_0000）放了四条指令：设好 a0、a1，再跳到内核。
把处理器的复位地址设成那里就行。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rv_dtb  # noqa: E402
import rvasm  # noqa: E402
from rv_fetch import download, sha256  # noqa: E402

HOME = ROOT / ".tools" / "linux"
ISS = ROOT / "iss" / "build" / "iss"
COMMIT = "7da8c6e486b7d510426b5c2283cd338abcf04eb7"
URL = f"https://raw.githubusercontent.com/cnlohr/mini-rv32ima-images/{COMMIT}/images/"
KERNELS = {             # 版本：（文件名，压缩包的 sha256）
    "6.1.14": ("linux-6.1.14-rv32nommu-cnl-1.zip",
               "add651195348b538c309becb39c5f8ef4f9d15ec275a2954b02016fc38091393"),
    "6.8-rc1": ("linux-6.8-rc1-rv32nommu-cnl-1.zip",
                "f6fa72e17ee810dfa42daec6d3836e427cadac3693069daa9a52d00055e4c056"),
}
# 输出里不该有的：内核出错；内存不够（没有 MMU 的内核给每个程序分配的内存必须是连续的一整块，所以内存小了，某些命令会失败）
TROUBLE = ("Oops", "Kernel panic", "page allocation failure", "Unable to allocate")
# 剧本：等到左边的文字出现，再敲进右边的命令；最后一项是命令的输出里应当有的文字
SESSION = [
    ("login:", "root", ""),
    ("~ # ", "uname -a", "riscv32 GNU/Linux"),
    ("~ # ", "cat /proc/cpuinfo", "isa\t\t: rv32ima"),
    ("~ # ", "cat /proc/interrupts", "timer"),
    ("~ # ", "echo $((6 * 7)) > /tmp/x; cat /tmp/x", "\n42"),
    ("~ # ", "poweroff", "Power down"),
]


def image(version: str) -> Path:
    return HOME / version / "Image"


def install(version: str) -> None:
    name, digest = KERNELS[version]
    where = HOME / version
    if image(version).exists():
        print(f"  已有  Linux {version}：{image(version).relative_to(ROOT)}")
        return
    archive = download(URL + name, HOME / name, digest)
    where.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        data = z.read("Image")
    part = where / "Image.part"
    part.write_bytes(data)
    part.replace(image(version))
    (where / "SOURCE.txt").write_text(f"Linux {version}，RV32，没有 MMU；GPL-2.0\n来自 {URL}{name}\n"
                                      f"压缩包 sha256 {digest}\n"
                                      f"Image  sha256 {sha256(image(version))}\n"
                                      "内核的配置见 https://github.com/cnlohr/mini-rv32ima 的 configs/\n",
                                      encoding="utf-8")
    archive.unlink()
    print(f"  完成  Linux {version}：{image(version).relative_to(ROOT)}，{len(data):,} 字节")


RAM, START = 0x8000_0000, 0x8040_0000                    # 内核连同它的 .bss 不到 4 MiB，后面就是启动指令和设备树


def size(text: str) -> int:
    return int(text[:-1]) << 20 if text[-1] in "mM" else int(text, 0)


def flat(a) -> bytes:
    """[内核][空白][启动指令][设备树]，从 RAM 的起点放起。"""
    kernel = image(a.kernel).read_bytes()
    stub = rvasm.assemble("""
        li   a0, 0                  # hart 的编号
        la   a1, tree               # 设备树的地址
        li   t0, 0x80000000
        jr   t0                     # 进入内核
        .balign 64
tree:   nop""", START)
    tree = rv_dtb.flatten(rv_dtb.platform(ram=size(a.ram), plic=a.plic, timebase=a.timebase,
                                          bootargs=a.bootargs))
    data = kernel + bytes(START - RAM - len(kernel))
    data += stub.data[:stub.symbols["tree"] - START] + tree
    return data + bytes(-len(data) % 4)


def boot(a) -> int:
    """在 iss 上启动。--console 时终端直接接到串口，否则照 SESSION 演一遍并检查。"""
    if not ISS.exists():
        print("FAIL  还没有编译 iss：先运行 make -C iss")
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        file, play = Path(tmp) / "linux.bin", Path(tmp) / "play.txt"
        file.write_bytes(flat(a))
        cmd = [str(ISS), "--ram", a.ram, "--pc", hex(START),
               str(file)] + (["--stats"] if a.stats else [])
        if a.console:
            return subprocess.run(cmd).returncode
        play.write_text("".join(f"< {wait}\n> {command}\n" for wait, command, _ in SESSION),
                        encoding="utf-8")
        p = subprocess.run(cmd + ["--script", str(play), "--max", str(a.max)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT)
    text = p.stdout.decode("utf-8", "replace").replace("\r", "")
    print(text)
    missing, at = [], 0
    for _, command, answer in SESSION:                   # 每条命令的回答要按次序出现
        found = text.find(answer, text.find(command, at)) if text.find(command, at) >= 0 else -1
        if found < 0:
            missing.append(command)
        else:
            at = found
    m = re.search(r"共执行 (\d+) 条指令，处理器时间 ([\d.]+) 秒", text)
    trouble = [t for t in TROUBLE if t in text]
    if p.returncode or missing or trouble or not m:
        print(f"FAIL  Linux {a.kernel}，内存 {a.ram}：退出码 {p.returncode}"
              + (f"，没有等到这些命令的结果：{missing}" if missing else "")
              + (f"，输出里有：{trouble}" if trouble else ""))
        return 1
    ready = re.search(r"等到“login:”，约 ([\d.]+)", text)
    print(f"PASS  Linux {a.kernel}，内存 {a.ram}：启动、登录、执行 {len(SESSION) - 1} 条命令、关机。"
          f"到登录提示约 {ready.group(1)} 百万条指令，到关机共 {int(m.group(1)) / 1e6:.1f} 百万条，"
          f"处理器时间 {m.group(2)} 秒")
    return 0


def main(check: bool = False) -> int:                     # tools/setup.py --linux 从这里进来
    if check:
        name, digest = KERNELS["6.1.14"]
        have = "已有" if image("6.1.14").exists() else "要下载"
        print(f"  {have}  {URL}{name}\n        1.4 MB，sha256 {digest}")
    else:
        install("6.1.14")
    return 0


def cli(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kernel", choices=list(KERNELS), default="6.1.14")
    ap.add_argument("--boot", action="store_true")
    ap.add_argument("--console", action="store_true")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--ram", default="64M")
    ap.add_argument("--no-plic", dest="plic", action="store_false")
    ap.add_argument("--flat", metavar="文件")
    ap.add_argument("--timebase", type=int, default=10_000_000)
    ap.add_argument("--bootargs", default="")
    ap.add_argument("--max", type=int, default=400_000_000)
    a = ap.parse_args(argv)
    install(a.kernel)
    if a.flat:
        data = flat(a)
        words = (f"{int.from_bytes(data[i:i + 4], 'little'):08x}\n" for i in range(0, len(data), 4))
        if a.flat.endswith(".hex"):
            Path(a.flat).write_text("".join(words))
        else:
            Path(a.flat).write_bytes(data)
        print(f"  {a.flat}：{len(data):,} 字节，放在 {RAM:#x}；从 {START:#x} 开始执行（内存至少 {a.ram}）")
    return boot(a) if a.boot or a.console else 0


if __name__ == "__main__":
    sys.exit(cli())
