"""把这一章的小实验核对一遍（make check-lab，不用做版图）：该对的对，故意弄错的要被发现。缺工具的几项礼貌地跳过。只用标准库。"""
from __future__ import annotations

import contextlib
import io
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "tools")]
import chip  # noqa: E402
import flop_power  # noqa: E402
import judge  # noqa: E402
import latch  # noqa: E402
import record  # noqa: E402
import ring  # noqa: E402
import size  # noqa: E402
import widget_check  # noqa: E402
from env import which  # noqa: E402

WORK = HERE / "build" / "ex"
# 练习的错误写法：（练习，说明，参考答案里的一段，换成什么）。判题的都得看得出来
WRONG = [
    ("diesize", "角上的 640 µm 忘了加", "side_um   = 2640", "side_um   = 2000"),
    ("diesize", "窄单元那一问忘了看电路", "narrow_um = 2144", "narrow_um = 1890"),
    ("taps", "少放一个抽头", "\n115\n", "\n"),
    ("taps", "有两个抽头挤在一起", "\n55\n", "\n47\n"),
    ("bank", "读出口的选择没有记住一个周期", "assign rdata = q[last];", "assign rdata = q[addr[10:9]];"),
    ("bank", "写的时候也改了选择", "if (en && we == 4'd0) last", "if (en) last"),
    ("bank", "四块一起动", "4'(en) << addr[10:9]", "{4{en}}"),
    ("dummy", "只隔开 0.40 µm", "GAP = 1.00, 5.00, 0.42", "GAP = 1.00, 5.00, 0.40"),
    ("dummy", "空地上补得太满", "goal=0.48", "goal=0.75"),
    ("probe", "名字一样就当成通的", "len(where[n]) > 1", "False"),
    ("probe", "只碰到一个角也算", "(wide > 0 or high > 0)", "True"),
    ("probe", "上下层碰到就算通", "(a, b) in NEXT or", "True or"),
]


def quiet(fn, *args) -> tuple[object, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        r = fn(*args)
    return r, out.getvalue()


def wrong_answers() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    bad = 0
    for name, say, old, new in WRONG:
        src = next(p for p in (HERE / "sol").glob(f"{name}.*") if p.suffix in (".txt", ".py", ".sv"))
        text = src.read_text(encoding="utf-8")
        if text.count(old) != 1:
            sys.exit(f"check_lab.py：{src.name} 里找不到要改的那一段：{old}")
        f = WORK / f"wrong_{name}{src.suffix}"
        f.write_text(text.replace(old, new), encoding="utf-8")
        ok, _ = quiet(getattr(judge, name), f)
        bad += bool(ok)
        print(f"  {'不对' if ok else 'ok  '}  练习 {name}，错误答案“{say}”{'没有被发现' if ok else '被挡住'}")
    return bad


def main() -> int:
    bad = 0
    least = size.for_pads(56)
    same = ring.gaps(14, least)[0] >= 0 > ring.gaps(14, least - 1)[0]
    bad += not same
    print(f"  {'ok  ' if same else '不对'}  56 个焊盘至少要 {least:g} µm：size.py 和焊盘环的脚本说的一样，再小 1 µm 就放不下")
    bad += wrong_answers()
    if which("ngspice"):
        bad += latch.check()
    else:
        print("跳过：没有 ngspice，闩锁的求解器没有和它对")
    if flop_power.LIB.exists() and which("sta"):
        bad += flop_power.main("check")
    else:
        print("跳过：没有 IHP 的标准单元库或者 OpenSTA，触发器的功耗没有核对")
    if (chip.PDK_ROOT / chip.PDK / "libs.ref" / "sg13g2_io").is_dir() and Path(chip.PY[0]).exists():
        for say, args in (("两份天线检查，说法和书里写的一样", ["ant.py"]), ("额外规则翻成了 Python：17 条各两块小版图，该报的报，不该报的不报", ["extra.py", "--selftest"])):
            r = subprocess.run([sys.executable, "-B", "chip.py", "tool", "python", *args], cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            bad += r.returncode != 0
            print(f"  ok    {say}" if r.returncode == 0 else f"  不对  {say}\n" + r.stdout.decode("utf-8", "replace"))
    else:
        print("跳过：没有版图工具或者 IHP 的工艺库，两份天线检查没有比，额外规则也没有考")
    bad += widget_check.main()
    bad += record.main(["check"])
    print("FAIL  check-lab" if bad else "PASS  check-lab")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
