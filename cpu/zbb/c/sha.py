#!/usr/bin/env python3
"""同一份 SHA-256，编译器不许用 / 许用 Zbb，在你的处理器上各跑一遍（make sha MSG="随便什么话" 调用）。

用法：python3 c/sha.py --vvp build/tb_core_trap.vvp --out build/sha [--msg 文字] [--json]
答案和 Python 自带的 hashlib 核对。c/*.hex 是事先编译好的（tests/build.py），所以没有装 RISC-V 编译器也能跑。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools"))
from env import tool_env  # noqa: E402

WHERE = 0x8000
KINDS = {"rv32i": "只用 RV32I", "zbb": "加上 Zbb"}


def pad(s: str, w: int, right: bool = False) -> str:
    gap = " " * max(0, w - sum(2 if ord(c) > 0x2E80 else 1 for c in s))
    return gap + s if right else s + gap


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vvp", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--msg", default="给处理器加指令")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    text = a.msg.encode("utf-8")
    if len(text) > 8000:
        sys.exit("文字太长：最多 8000 个字节")
    want = hashlib.sha256(text).hexdigest()
    a.out.mkdir(parents=True, exist_ok=True)
    rows, bad = [], 0
    for kind, title in KINDS.items():
        code = (HERE / f"sha256_{kind}.hex").read_text(encoding="utf-8").split()
        body = text + bytes(-len(text) % 4)
        words = code + ["00000000"] * (WHERE // 4 - len(code)) + [f"{len(text):08x}"] + [f"{int.from_bytes(body[k:k + 4], 'little'):08x}" for k in range(0, len(body), 4)]
        hexf, regs = a.out / f"{kind}.hex", a.out / f"{kind}.regs"
        hexf.write_text("\n".join(words) + "\n", encoding="utf-8")
        p = subprocess.run(["vvp", "-n", a.vvp, f"+hex={hexf}", f"+regs={regs}", "+max=4000000"], env=tool_env(), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        got = re.search(r"\b[0-9a-f]{64}\b", p.stdout)
        x = regs.read_text().split() if regs.exists() else []
        ok = p.returncode == 0 and bool(got) and got.group() == want
        bad += not ok
        if not ok and not a.json:
            print(p.stdout.rstrip()[-400:])
        rows.append({"kind": kind, "title": title, "ok": ok, "digest": got.group() if got else "", "cycles": int(x[10], 16) if ok else 0, "insns": int(x[11], 16) if ok else 0,
                     "bytes": 4 * len(code)})
    if a.json:
        print(json.dumps({"msg": a.msg, "size": len(text), "want": want, "rows": rows}, ensure_ascii=False))
        return 1 if bad else 0
    print(f"“{a.msg}”，{len(text)} 个字节\n  {pad('hashlib', 12)}{want}")
    for r in rows:
        print(f"  {pad(r['title'], 12)}{r['digest'] or '（没有结果）'}  {'一致' if r['ok'] else '不对'}")
    if bad:
        print("FAIL  和 hashlib 不一致")
        return 1
    x, y = rows
    print("  " + pad("", 12) + pad("周期", 8, True) + pad("指令", 8, True) + pad("程序大小", 14, True))
    for r in rows:
        print("  " + pad(r["title"], 12) + pad(str(r["cycles"]), 8, True) + pad(str(r["insns"]), 8, True) + pad(f"{r['bytes']} 字节", 14, True))
    print(f"PASS  两次的答案都对；用上 Zbb，周期少了 {100 * (x['cycles'] - y['cycles']) / x['cycles']:.0f}%，快到 {x['cycles'] / y['cycles']:.2f} 倍")
    return 0


if __name__ == "__main__":
    sys.exit(main())
