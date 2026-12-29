"""把要跑很久的结果录下来，存进各章目录的 rec/：没有装版图工具的人也能看，网页上引用的就是它们。只用标准库。

每一章在自己的目录里放一个 runs.py：

    from record import Recorder                      （先把 ../lib 加进 sys.path）
    R = Recorder(__file__, {
        "adder_layout": ("加法器：三组版图的成绩", ["python3 -B compare.py layout"], ["compare.py", "adders.py", "../lib/*.py"]),
    })
    R.main()

    python3 runs.py                 录了哪些，和现在的源文件还对不对得上
    python3 runs.py show NAME       打印录下来的一份
    python3 runs.py NAME … | all    重新录；命令失败就不存
    python3 runs.py check           有一份过期就退出码 1

每一份两个文件：rec/NAME.txt 是命令的输出，rec/NAME.json 记着日期、用了多久、当时每个源文件的指纹。指纹不算注释和空白。
"""
from __future__ import annotations

import ast
import datetime
import hashlib
import io
import json
import re
import shlex
import subprocess
import sys
import time
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def bare(path: Path) -> bytes:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix in (".sv", ".v", ".cpp"):
        text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.S)
    elif path.suffix == ".py":
        return python(text)
    elif path.suffix in (".tcl", ".sdc", ".yaml"):
        text = re.sub(r"(^|\s;?)#[^\n]*", " ", text)
    return " ".join(text.split()).encode()


def python(text: str) -> bytes:
    """Python 源文件：去掉注释和说明文字，别的都算。三引号里的 Tcl、Verilog 是程序的一部分，改了就要重录；只有单独成一句的字符串才是说明文字。
    只按位置删，不看 Python 怎样切分源码：各个版本切得不一样，指纹却要一样。"""
    rows = [x.encode() for x in text.split("\n")]
    cut = [(n.lineno, n.col_offset, n.end_lineno, n.end_col_offset) for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)]
    lines = text.split("\n")
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        if t.type == tokenize.COMMENT:
            line, col = t.start
            cut.append((line, len(lines[line - 1][:col].encode()), line, len(rows[line - 1])))
    for a, x, b, y in sorted(cut, reverse=True):
        rows[a - 1:b] = [rows[a - 1][:x] + rows[b - 1][y:]]
    return b"\n".join(r.rstrip() for r in rows if r.strip())


class Recorder:
    def __init__(self, where: str, runs: dict):
        self.here, self.runs = Path(where).resolve().parent, runs
        self.rec = self.here / "rec"

    def prints(self, name: str) -> dict[str, str]:
        out = {}
        for pat in self.runs[name][2]:
            base, p = self.here, pat
            while p.startswith("../"):
                base, p = base.parent, p[3:]
            for f in sorted(base.glob(p)):
                if f.is_file() and "__pycache__" not in f.parts and "build" not in f.relative_to(ROOT).parts:
                    out[str(f.relative_to(ROOT))] = hashlib.sha256(bare(f)).hexdigest()[:16]
        return out

    def state(self, name: str) -> tuple[bool, str]:
        info = json.loads((self.rec / f"{name}.json").read_text(encoding="utf-8"))
        old, now = info["inputs"], self.prints(name)
        bad = [k for k in sorted({*old, *now}) if old.get(k) != now.get(k)]
        say = "录了以后，源文件没有改过" if not bad else "过期了，录了以后改过 " + "、".join(Path(b).name for b in bad[:4]) + (" 等" if len(bad) > 4 else "")
        return not bad, f"{info['date']} 录，{say}"

    def record(self, name: str) -> bool:
        note, cmds, _ = self.runs[name]
        t0, text, before = time.time(), "", self.prints(name)
        print(f"── 录 {name}：{note}", flush=True)
        for cmd in cmds:
            a = shlex.split(cmd)
            if a[0] == "python3":
                a[0] = sys.executable
            p = subprocess.run(a, cwd=self.here, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            text += p.stdout.decode("utf-8", "replace")
            if p.returncode:
                print(text + f"FAIL  {name}：退出码 {p.returncode}，没有存")
                return False
        text = text.replace(str(ROOT) + "/", "")
        self.rec.mkdir(exist_ok=True)
        (self.rec / f"{name}.txt").write_text(text, encoding="utf-8")
        info = {"note": note, "date": datetime.date.today().isoformat(), "seconds": round(time.time() - t0, 1), "inputs": before}
        (self.rec / f"{name}.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(text.rstrip() + f"\n存好了：rec/{name}.txt，{time.time() - t0:.0f} 秒")
        return True

    def main(self, args: list[str] | None = None) -> None:
        args = sys.argv[1:] if args is None else args
        have = [n for n in self.runs if (self.rec / f"{n}.txt").exists()]
        if args[:1] == ["show"] and len(args) == 2:
            if args[1] not in have:
                sys.exit(f"没有录过 {args[1]}。有的是：" + "、".join(have))
            print(f"（{self.runs[args[1]][0]}，{self.state(args[1])[1]}）")
            print((self.rec / f"{args[1]}.txt").read_text(encoding="utf-8").rstrip())
            return
        if not args or args == ["check"]:
            rows = {n: self.state(n) for n in have}
            for n, (ok, say) in rows.items():
                print(f"  {'ok  ' if ok else '过期'}  {n:<24}{say}")
            bad = [n for n, (ok, _) in rows.items() if not ok]
            print(f"FAIL  {len(bad)} 份过期了，重新录：python3 runs.py {' '.join(bad)}" if bad else f"PASS  {len(rows)} 份录下来的结果和现在的源文件对得上")
            sys.exit(1 if bad and args else 0)
        names = list(self.runs) if args == ["all"] else args
        if any(n not in self.runs for n in names):
            sys.exit("可以录的：" + " ".join(self.runs))
        sys.exit(0 if all([self.record(n) for n in names]) else 1)
