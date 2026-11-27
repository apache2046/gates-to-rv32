#!/usr/bin/env python3
"""把 isa/rv32ui/*.S 编译成 $readmemh 用的 hex 文件。

用法：
    python3 -B cpu/riscv-tests/build.py [测试名 ...] [--cc riscv64-elf-gcc] [--check]

    不给测试名 = 构建 isa/rv32ui/ 下的全部测试。
    --check     在临时目录里重新构建，并与仓库里已有的 hex/*.hex、hex/*.dump 比较，
                有差异则退出码为 1（不修改 hex/）。
    --keep-build  保留 build/ 目录（默认构建成功后删除）。

产物：
    hex/<test>.hex   每行一个 8 位小写十六进制字(小端)，从地址 0 开始，无地址标记
    hex/<test>.dump  objdump -d -M no-aliases,numeric 反汇编

只用标准库；所有子进程都用参数列表调用。
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RAM_SIZE = 64 * 1024
CFLAGS = [
    "-march=rv32i_zicsr", "-mabi=ilp32", "-static", "-nostdlib", "-nostartfiles",
    "-mcmodel=medany", "-fvisibility=hidden", "-mno-relax",
]
# 反汇编里除 ebreak 外不允许出现的助记符（csr* 指令、ecall、mret 等）
FORBIDDEN = re.compile(
    r"\t(csr\w*|ecall|mret|sret|uret|wfi|unimp|fence\w*|sfence\.vma)\b")


def die(msg):
    print("错误：" + msg, file=sys.stderr)
    sys.exit(2)


def run(args, **kw):
    r = subprocess.run(args, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        die("命令失败：%s\n%s%s" % (" ".join(args), r.stdout, r.stderr))
    return r.stdout


def tool(cc, name):
    """由 gcc 的名字推出 objcopy / objdump 的名字（riscv64-elf-gcc -> riscv64-elf-objcopy）。"""
    if cc.endswith("gcc"):
        return cc[:-3] + name
    return "riscv64-elf-" + name


def all_tests():
    d = os.path.join(HERE, "isa", "rv32ui")
    return sorted(f[:-2] for f in os.listdir(d) if f.endswith(".S"))


def build_one(name, cc, objcopy, objdump, build_dir, hex_dir):
    src = os.path.join(HERE, "isa", "rv32ui", name + ".S")
    if not os.path.isfile(src):
        die("找不到测试源文件 " + src)
    elf = os.path.join(build_dir, name + ".elf")
    run([cc] + CFLAGS + [
        "-I" + os.path.join(HERE, "env"),
        "-I" + os.path.join(HERE, "isa", "macros", "scalar"),
        "-T" + os.path.join(HERE, "env", "link.ld"),
        "-Wl,--no-relax",
        src, "-o", elf])

    # _start 必须在地址 0
    syms = run([objdump, "-t", elf])
    m = re.search(r"^([0-9a-f]+) .*\s_start$", syms, re.M)
    if not m or int(m.group(1), 16) != 0:
        die("%s：_start 不在地址 0（%s）" % (name, m.group(1) if m else "未找到"))

    binf = os.path.join(build_dir, name + ".bin")
    run([objcopy, "-O", "binary", elf, binf])
    with open(binf, "rb") as f:
        data = f.read()
    if len(data) > RAM_SIZE:
        die("%s：镜像 %d 字节，超过 %d 字节的 RAM" % (name, len(data), RAM_SIZE))
    data += b"\0" * (-len(data) % 4)
    lines = ["%08x" % int.from_bytes(data[i:i + 4], "little")
             for i in range(0, len(data), 4)]
    with open(os.path.join(hex_dir, name + ".hex"), "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    dump = run([objdump, "-d", "-M", "no-aliases,numeric", elf])
    # 去掉含 ELF 路径的那一行，使 dump 与构建目录无关
    dump = "\n".join(l for l in dump.split("\n") if "file format" not in l)
    bad = [l for l in dump.split("\n") if FORBIDDEN.search(l)]
    if bad:
        die("%s：反汇编里出现不允许的指令：\n%s" % (name, "\n".join(bad[:5])))
    with open(os.path.join(hex_dir, name + ".dump"), "w", newline="\n") as f:
        f.write(dump)
    return len(data), len(lines)


def build_all(names, cc, build_dir, hex_dir):
    objcopy, objdump = tool(cc, "objcopy"), tool(cc, "objdump")
    os.makedirs(build_dir, exist_ok=True)
    os.makedirs(hex_dir, exist_ok=True)
    for n in names:
        size, words = build_one(n, cc, objcopy, objdump, build_dir, hex_dir)
        print("%-8s %6d 字节  %5d 字" % (n, size, words))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("names", nargs="*", help="测试名（不带 .S）；缺省为全部")
    ap.add_argument("--cc", default="riscv64-elf-gcc")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--keep-build", action="store_true")
    a = ap.parse_args()

    avail = all_tests()
    names = a.names or avail
    for n in names:
        if n not in avail:
            die("未知测试 %s（可选：%s）" % (n, " ".join(avail)))

    hex_dir = os.path.join(HERE, "hex")
    if a.check:
        tmp = tempfile.mkdtemp(prefix="rvtests_check_")
        try:
            new_hex = os.path.join(tmp, "hex")
            build_all(names, a.cc, os.path.join(tmp, "build"), new_hex)
            diffs = 0
            for n in names:
                for ext in (".hex", ".dump"):
                    old = os.path.join(hex_dir, n + ext)
                    new = os.path.join(new_hex, n + ext)
                    if not os.path.isfile(old):
                        print("缺少已提交的文件：hex/" + n + ext)
                        diffs += 1
                    elif open(old, "rb").read() != open(new, "rb").read():
                        print("内容不同：hex/" + n + ext)
                        diffs += 1
            if diffs:
                print("检查失败：%d 个文件有差异" % diffs)
                sys.exit(1)
            print("检查通过：%d 个测试的 hex / dump 与重新构建的结果一致" % len(names))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return

    build_dir = os.path.join(HERE, "build")
    build_all(names, a.cc, build_dir, hex_dir)
    if not a.keep_build:
        shutil.rmtree(build_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
