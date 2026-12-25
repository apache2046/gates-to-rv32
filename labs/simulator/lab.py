"""本目录几个脚本共用的小工具：运行命令、编译两种仿真器的模型、按显示宽度补空格。"""
import subprocess
import sys


def run(cmd, timeout=600):
    """运行一条命令，返回（退出码，全部输出）。超时返回 124。"""
    try:
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        return p.returncode, p.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as err:
        return 124, (err.stdout or b"").decode("utf-8", "replace")


def must(cmd):
    """编译这类不该失败的命令：失败就把输出打印出来并退出。"""
    code, out = run(cmd)
    if code:
        sys.exit(f"{out}\nFAIL  没有编译通过：{' '.join(cmd)}")


def icarus(top, files, out, *flags):
    must(["iverilog", "-g2012", *flags, "-s", top, "-o", out, *files])
    return ["vvp", "-n", out]


def verilator(top, files, folder, *flags):
    must(["verilator", "--binary", "--timing", "--assert", "-Wno-fatal", "-Wno-lint", "-Wno-TIMESCALEMOD", *flags,
          "--top-module", top, "-Mdir", folder, "-o", "sim", *files])
    return [f"{folder}/sim", "+verilator+quiet"]


def pad(text, width):
    """右边补空格到 width 格。汉字和全角标点在终端里占两格。"""
    return text + " " * max(0, width - sum(2 if ord(ch) > 0x2e7f or ch in "“”…" else 1 for ch in text))
