#!/usr/bin/env python3
"""rv_sail —— RISC-V 官方的形式化模型 Sail，当作第二份独立的参照。

我们自己写的两个模拟器（iss/ 和 rvsim.py）结果一致，说明不了它们都对：同一个人读同一段手册，会错在同一个地方。
Sail 模型由 RISC-V 国际基金会维护（github.com/riscv/sail-riscv），手册里的伪代码就取自它。这个文件负责：
下载它的模拟器，把它配置成和课程的处理器一样，运行一个程序，再把它的输出翻译成我们的退休记录格式。
用它来做的比较见 rv_crosscheck.py。

    python3 tools/rv_sail.py --install          下载（2.3 MB，装进 .tools/，带 sha256 校验）
    python3 tools/rv_sail.py prog.hex --stop 0x800001f0 -o prog.lines
                                               运行一个大地图的程序，到这个地址为止，写出退休记录（格式见 rvcheck.py）
"""
from __future__ import annotations

import argparse
import json
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rvsim  # noqa: E402

VERSION = "0.17.1"
URL = f"https://github.com/riscv/sail-riscv/releases/download/{VERSION}/"
PACKAGES = {            # (系统, 处理器)：文件名，sha256
    ("Darwin", "arm64"): ("sail-riscv-Mac-arm64.tar.gz",
                          "d4cb62003cac4e4b6771ea60477dc8d68ba0844e0afacb12ba1466bb9d801f3b"),
    ("Linux", "aarch64"): ("sail-riscv-Linux-aarch64.tar.gz",
                           "6a322a627bbcb2fb378544521eede90f8a652bc018c41528774196618c9d39d8"),
    ("Linux", "x86_64"): ("sail-riscv-Linux-x86_64.tar.gz",
                          "840cc6e51834ad9ef2906bb96f948aee6d5e18ddbe6d40fc30310c58b9d8893d"),
}
HOME = ROOT / ".tools" / f"sail-riscv-{VERSION}"
BASE = 0x8000_0000
KEEP = {"M", "A", "C", "Zca", "U", "Zicsr", "Zifencei", "Zicntr", "Zihintpause"}        # 课程的处理器有的扩展


def simulator() -> Path | None:
    exe = HOME / "bin" / "sail_riscv_sim"
    return exe if exe.exists() else None


def install() -> int:
    from rv_fetch import download
    key = (platform.system(), platform.machine())
    if key not in PACKAGES:
        print(f"没有给 {key[0]} {key[1]} 预先编译好的 Sail；交叉检查可以不做，别的都不受影响")
        return 1
    if simulator():
        print(f"{HOME.relative_to(ROOT)} 已经装好")
        return 0
    name, digest = PACKAGES[key]
    archive = download(URL + name, ROOT / ".tools" / "dl" / name, digest)
    # 先解到临时目录，完整了再改名
    with tempfile.TemporaryDirectory(dir=ROOT / ".tools", prefix="unpack-") as tmp:
        with tarfile.open(archive) as tar:
            try:
                tar.extractall(tmp, filter="tar")        # 较新的 Python：拒绝写到目标目录之外的成员
            except TypeError:
                tar.extractall(tmp)
        next(Path(tmp).iterdir()).rename(HOME)
    archive.unlink()
    print(f"PASS  Sail 模型 {VERSION} 装在 {HOME.relative_to(ROOT)}")
    return 0


def config(ram: int) -> dict:
    """从 Sail 自带的 RV32 配置出发，关掉课程的处理器没有的东西。"""
    text = (HOME / "share/sail-riscv/config/rv32d_v128_e32.json").read_text(encoding="utf-8")
    text = "\n".join(re.sub(r"(^|\s)//.*$", "", t) for t in text.split("\n"))
    cfg = json.loads(re.sub(r",(\s*[}\]])", r"\1", text))

    for name, ext in cfg["extensions"].items():
        if "supported" in ext:
            ext["supported"] = name in KEEP
        if "mutable_misa" in ext:
            ext["mutable_misa"] = False                  # misa 只读
    cfg["extensions"]["V"]["support_level"] = "Disabled"
    for name in ("Smstateen", "Ssstateen"):
        cfg["extensions"]["Stateen"][name]["supported"] = False
    for item in cfg["extensions"]["S"]["interrupts"].values():
        item["supported"] = False

    base, bits = cfg["base"], lambda v: {"len": 32, "value": f"0x{v:x}"}
    base["writable_fiom"] = False
    base["writable_hpm_counters"] = bits(0)              # mhpmcounter3 – 31 固定读出 0
    base["hpmevent_width_bits"] = 32
    base["mcounteren_writable_bits"] = bits(7)
    base["mcountinhibit"]["supported"] = False
    base["xtval_nonzero"]["software_breakpoint"] = False                # ebreak 的 mtval 写 0
    base["reserved_behavior"]["illegal_privilege"] = "IllegalPriv_Lowest"
    base["mstatus"] = {"fs_legal_states": "ExtContext_Off", "vs_legal_states": "ExtContext_Off"}

    cfg["memory"]["physaddr_bits"] = 32
    cfg["memory"]["pmp"].update(count=0, usable_count=0)
    fault = {"load_store": {"Some": "AlignmentException"}, "vector": {"None": None},
             "amo": {"Some": "AlignmentException"},
             "lrsc": {"Some": "AlignmentException"}}
    cfg["memory"]["misaligned"]["exceptions"] = fault    # 不对齐的访存一律引发异常
    device, main = cfg["memory"]["regions"][1], cfg["memory"]["regions"][2]

    def region(like: dict, start: int, size: int) -> dict:
        new = json.loads(json.dumps(like))
        new["base"]["value"], new["size"]["value"] = f"0x{start:x}", f"0x{size:x}"
        new["attributes"]["misaligned_exceptions"].update(amo="AlignmentException",
                                                          lrsc="AlignmentException",
                                                          load_store={"Some": "AlignmentException"})
        return new

    cfg["memory"]["regions"] = [region(device, 0x0010_0000, 0x1000),
                                region(device, 0x0200_0000, 0x1_0000),
                                region(device, 0x1000_0000, 0x1000), region(main, BASE, ram)]
    cfg["platform"]["simple_interrupt_generator"]["supported"] = False
    cfg["platform"]["reservation"].update(reservation_set_size_exp=2,
                                          require_exact_reservation_addr=True)
    # wfi 不等待；U 态里 mstatus.TW = 1 时引发非法指令异常（规范也允许当作空操作，课程选的是一律引发）
    cfg["platform"].update(instructions_per_tick=1, wfi_is_nop=False, max_time_to_wait=0,
                           wfi_available_to_user_mode=True)
    return cfg


def write_elf(path: Path, data: bytes, base: int = BASE) -> None:
    """最小的 ELF：一个文件头、一个程序头，后面就是内容。Sail 只认 ELF。"""
    def words(*v: int) -> bytes:
        return b"".join((x & 0xFFFF_FFFF).to_bytes(4, "little") for x in v)
    head = b"\x7fELF\x01\x01\x01" + bytes(9) + words(243 << 16 | 2, 1, base, 52, 0, 0,
                                                     32 << 16 | 52, 1, 0)
    path.write_bytes(head + words(1, 84, base, base, len(data), len(data), 7, 4) + data)


def run(elf: Path, stop: int, trace: Path, ram: int = 1 << 20, limit: int = 2_000_000) -> str:
    """运行到 pc = stop 为止，把 Sail 的原始输出写进 trace；返回它打印到屏幕上的话。"""
    exe = simulator()
    if exe is None:
        raise FileNotFoundError("还没有安装 Sail：python3 tools/rv_sail.py --install")
    cfg = trace.with_suffix(".json")
    cfg.write_text(json.dumps(config(ram), indent=1))
    trace.unlink(missing_ok=True)
    p = subprocess.run([str(exe), "--config", str(cfg), "--trace-instr", "--trace-gpr",
                        "--trace-mem", "--trace-exception", "--trace-interrupt",
                        "--disable-trap-loop-detection", "--trace-output", str(trace),
                        "--inst-limit", str(limit), "--stop-at-pc", f"0x{stop:x}", str(elf)],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if not trace.exists():
        raise RuntimeError(f"Sail 没有运行：{p.stdout}{p.stderr}")
    return p.stdout + p.stderr


# Sail 给异常和中断起的名字 → 编号
CAUSES = {"misaligned-fetch": 0, "fetch-access-fault": 1, "illegal-instruction": 2,
          "software-breakpoint": 3, "misaligned-load": 4,
          "load-access-fault": 5, "misaligned-store/amo": 6, "store/amo-access-fault": 7,
          "u-call": 8, "m-call": 11,
          "machine-software-interrupt": 3, "machine-timer-interrupt": 7,
          "machine-external-interrupt": 11}
EVENT = re.compile(r"\[\d+\] \[(?P<mode>[MU])\]: 0x(?P<pc>\w+) \(0x(?P<insn>\w+)\)"
                   r"|x(?P<rd>\d+) <- 0x(?P<value>\w+)"
                   r"|mem\[(?:W|RW),0x(?P<addr>\w+)\] <- 0x(?P<data>\w+)"
                   r"|handling (?P<kind>exc|int)#(?P<name>\S+) at priv . \| tval=0x(?P<tval>\w+)")


def retire_lines(trace: Path) -> list[str]:
    """把 Sail 的输出翻译成退休记录，一条指令一行。"""
    lines: list[str] = []
    now: dict | None = None                              # 正在拼的这一条
    irq = ""

    def finish() -> None:
        nonlocal now
        if now:
            lines.append("{pc:08x} {insn:08x} x{rd:02d} {value:08x} "
                         "{addr:08x} {mask:x} {data:08x}{flags}".format(**now))
        now = None

    for text in trace.read_text().split("\n"):
        m = EVENT.match(text)
        if not m:
            continue
        if m["pc"]:
            finish()
            now = dict(pc=int(m["pc"], 16), insn=int(m["insn"], 16), rd=0, value=0, addr=0, mask=0,
                       data=0, flags=irq)
            irq = ""
        elif m["rd"] and now:
            now.update(rd=int(m["rd"]), value=int(m["value"], 16))
        elif m["addr"] and now:
            now.update(addr=int(m["addr"], 16), mask=(1 << len(m["data"]) // 2) - 1,
                       data=int(m["data"], 16))
        elif m["kind"] == "int":
            finish()
            irq = f" I{CAUSES[m['name']]:x}"
        elif m["kind"] == "exc":
            cause = CAUSES[m["name"]]
            if cause == 1:                               # 取不到指令：Sail 不打印这一条，地址在 tval 里
                finish()
                now = dict(pc=int(m["tval"], 16), insn=0, flags=irq)
                irq = ""
            now.update(rd=0, value=0, addr=0, mask=0, data=0)            # 引发异常的指令什么都没有做成
            now["flags"] = f" T{cause:x}" + (" I" if now["flags"] else "")
            finish()
    finish()
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hex", nargs="?")
    ap.add_argument("-o", "--output")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--stop", type=lambda s: int(s, 0), default=0)
    a = ap.parse_args(argv)
    if a.install:
        return install()
    data = b"".join(w.to_bytes(4, "little") for w in rvsim.read_hex(a.hex))
    out = Path(a.output)
    write_elf(out.with_suffix(".elf"), data)
    run(out.with_suffix(".elf"), a.stop, out.with_suffix(".sail"))
    lines = retire_lines(out.with_suffix(".sail"))
    out.write_text("".join(t + "\n" for t in lines))
    print(f"{out}：{len(lines)} 条指令")
    return 0


if __name__ == "__main__":
    sys.exit(main())
