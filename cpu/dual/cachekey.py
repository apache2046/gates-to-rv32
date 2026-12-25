"""matrix.py 的一格要重跑几十秒，所以结果都记下来。什么时候才算“没有变，不用重跑”？

不看生成器、汇编器和模拟器的源码，只看它们*做出来的东西*：要跑的程序，和模拟器给出的标准答案。
rvgen.py 里改了一行注释，生成的程序一个字也没有变，一百多格就都还算数。
"""
from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

ISS = ROOT / "iss/build/iss"
HEX = ROOT / "cpu/tests/hex"


def sha(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.read_bytes() if isinstance(p, Path) else str(p).encode())
    return h.hexdigest()[:20]


def make(here: Path, *args: str) -> str:
    return subprocess.run(["make", "-s", *args], cwd=here, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True).stdout


def programs(here: Path, target: str, progs: list[str]) -> tuple[str, list[Path]]:
    """make 的一个目标要跑哪些程序：（内存地图，十六进制文件）。随机程序照原样生成一遍，放在自己的目录里。"""
    name, *flags = shlex.split(target)
    box = f"build/key_{name}"
    shutil.rmtree(here / box, ignore_errors=True)
    if name == "vsim-rvtests":
        return "small", sorted(HEX.glob("small/rv32ui/*.hex"))
    if name == "platform":
        return "platform", sorted(HEX.glob("platform/*/*.hex"))
    if name in ("cosim-all", "model"):
        files = [f"{box}/{p}.hex" for p in progs]
        make(here, f"B={box}", *files)
        return "small", [here / f for f in files] + (sorted(HEX.glob("small/rv32ui/*.hex")) if name == "model" else [])
    line = next((t for t in make(here, "-n", name, *flags, f"B={box}").split("\n") if "rvgen.py --emit" in t), "")
    if not line:
        return "small", []                               # 形式验证：没有程序
    subprocess.run(shlex.split(line), cwd=here, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=True)
    return re.search(r"--map (\w+)", line).group(1), sorted((here / re.search(r"--emit (\S+)", line).group(1)).glob("*.hex"))


def answers(files: list[Path], where: str, isa: str) -> str:
    """每个程序的内容，加上模拟器执行它的记录。"""
    parts: list = []
    with tempfile.TemporaryDirectory() as d:
        for f in files:
            log = Path(d) / "trace"
            log.unlink(missing_ok=True)                  # 上一个程序的记录，不能算到这一个头上
            subprocess.run([str(ISS), "--map", where, "--isa", isa, "--lines", str(log), str(f)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            parts += [f.name, f, sha(log) if log.exists() else "没有记录"]
    return sha(*parts)


def fingerprints(here: Path, targets: dict[str, str]) -> dict[str, str]:
    """检查的名字 → 它要跑的程序和标准答案的指纹。工具的源码没有变，就直接用上次算好的。"""
    mk = (here / "Makefile").read_text(encoding="utf-8")
    isa, progs = (re.search(rf"^{k}\s*=\s*(.*)$", mk, re.M).group(1).strip() for k in ("ISA", "PROGS"))
    src = [p for n in progs.split() for p in (here / f"prog/{n}.s", ROOT / f"cpu/prog/{n}.s") if p.exists()]
    tools = sorted([*(ROOT / "tools").glob("rv*.py"), *(p for p in (ROOT / "iss").glob("*") if p.suffix in (".cpp", ".h"))])
    quick = sha(json.dumps(targets), mk, *src, *tools, *sorted(HEX.rglob("*.hex")), ISS.exists())
    store = here / "build/cachekey.json"
    old = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    if old.get("quick") != quick:
        got = {}
        for name, target in targets.items():
            where, files = programs(here, target, progs.split())
            got[name] = answers(files, where, isa) if ISS.exists() or not files else sha(*files, *tools)
        old = {"quick": quick, "prints": got}
        store.write_text(json.dumps(old), encoding="utf-8")
    return old["prints"]
