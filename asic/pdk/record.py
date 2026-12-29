"""要装全套工艺库才能跑的几个实验，结果录在 rec/ 里：没装的人也看得到，网页引用的也是它们。只用标准库。

    python3 record.py               录了哪些，哪天录的，录了以后脚本改过没有
    python3 record.py wires rules   重新录这几份；all 是全部
    python3 record.py check         有一份过期就退出码 1
"""
from __future__ import annotations

import datetime
import hashlib
import json
import re
import subprocess
import sys

from kit import HERE, REC, ROOT

SAME = ["kit.py", "draw.py", "readtech.py"]
RUNS = {   # 名字: (命令, 依赖哪些文件)
    "wires": (["extract.py", "wires"], ["extract.py", *SAME]),
    "rv32": (["extract.py", "rv32"], ["extract.py", *SAME]),
    "where": (["where.py"], ["where.py", *SAME]),
    "rules": (["rules.py"], ["rules.py", "deck.py", "mini.py", "broken/*.txt", *SAME]),
    "cover": (["cover.py"], ["cover.py", "kit.py"]),
    "others": (["others.py"], ["others.py", "kit.py"]),
}


def prints(name: str) -> dict[str, str]:
    """每个源文件的指纹。注释和空白不算。"""
    out = {}
    for pat in RUNS[name][1]:
        for p in sorted(HERE.glob(pat)):
            text = re.sub(r"(^|\s)#[^\n]*", " ", p.read_text(encoding="utf-8"))
            out[p.name] = hashlib.sha256(" ".join(text.split()).encode()).hexdigest()[:16]
    return out


def main(args: list[str]) -> int:
    if not args or args == ["check"]:
        bad = 0
        for n in RUNS:
            f = REC / f"{n}.json"
            info = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"date": "没有录过", "inputs": {}}
            now = prints(n)
            old = [k for k in now if info["inputs"].get(k) != now[k]]
            bad += bool(old)
            print(f"  {'过期' if old else 'ok  '}  {n:<8}{info['date']}" + (f"  改过 {'、'.join(old)}" if old else ""))
        print("FAIL  有过期的：python3 record.py all" if bad else f"PASS  {len(RUNS)} 份录下来的结果和现在的脚本对得上")
        return bool(bad and args)
    for n in RUNS if args == ["all"] else args:
        if n not in RUNS:
            sys.exit(__doc__)
        before = prints(n)
        p = subprocess.run([sys.executable, "-B", *RUNS[n][0]], cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text = p.stdout.decode("utf-8", "replace").replace(str(ROOT) + "/", "")
        if p.returncode or "下面是录下来的结果" in text:
            print(text + f"\nFAIL  {n}：没有存")
            return 1
        REC.mkdir(exist_ok=True)
        (REC / f"{n}.txt").write_text(text, encoding="utf-8")
        (REC / f"{n}.json").write_text(json.dumps({"date": datetime.date.today().isoformat(), "inputs": before}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(text.rstrip() + f"\n存好了：rec/{n}.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
