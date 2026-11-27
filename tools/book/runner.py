"""Run the commands quoted in the book and cache their output.

A command's cache key covers the command text and every source file in its
working directory (plus extra `deps`), so a page shows stale output only if
nothing it depends on changed.  `build/`, `obj_dir/` and dumps are ignored.
Files a figure needs from a run (a VCD, a report) are snapshotted next to the
cached output, so a later command that rewrites them cannot change the figure.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from env import ROOT, tool_env  # noqa: E402

CACHE = ROOT / "build" / "cache"
SKIP_DIRS = {"build", "obj_dir", "__pycache__", "work", ".sby"}
SKIP_SUFFIX = {".vcd", ".fst", ".vvp", ".log", ".pyc", ".o", ".d", ".png"}
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
STATS = {"hit": 0, "run": 0, "secs": 0.0}
FRESH = False          # set by build.py --fresh
LOG: list[dict] = []   # every command of this build, for the build report


@dataclass
class Result:
    out: str
    rc: int
    secs: float
    cached: bool
    files: dict[str, Path] = field(default_factory=dict)   # snapshots of the `save` paths


NOT_LAB_TOOLS = {"check_labs.py", "qa_figs.py", "qa_shots.py", "shot.py", "trylab.py", "setup.py"}


def _digest_tree(folder: Path, h) -> None:
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts):
            continue
        if p.is_file() and p.suffix not in SKIP_SUFFIX:
            h.update(str(rel).encode())
            h.update(p.read_bytes())


# Directories whose Makefile drives another one's Makefile or reads its sources.
BUILDS_ON = {"soc": ["cpu"], "fpga": ["soc", "cpu"]}
EXTRA_SOURCES = {"soc": ["cpu/rtl"], "fpga": ["cpu/rtl", "cpu/tb/depth_top.sv", "soc/rtl", "soc/sw", "soc/Makefile"],
                 "asic": ["cpu/rtl", "cpu/tb/core_top.sv", "soc/rtl/ram.sv"]}


def _course_tools(rel: str, cmd: str) -> list[str]:
    """The tools/*.py a command in directory `rel` can reach: those named on the command line or in the Makefiles it
    runs through, plus whatever they import.  (So adding an unrelated tool does not invalidate the cache.)"""
    have = {p.stem for p in (ROOT / "tools").glob("*.py")} - {n[:-3] for n in NOT_LAB_TOOLS}
    texts = [cmd]
    for d in [rel, *BUILDS_ON.get(rel, [])]:
        mk = ROOT / d / "Makefile"
        if mk.is_file():
            texts.append(mk.read_text(encoding="utf-8"))
    names = {m for t in texts for m in re.findall(r"\b(\w+)\.py\b", t)} & have
    todo = list(names)
    while todo:                                   # follow imports between the tools
        src = (ROOT / "tools" / f"{todo.pop()}.py").read_text(encoding="utf-8")
        for m in re.findall(r"^\s*(?:from|import)\s+(\w+)", src, re.M):
            if m in have and m not in names and m != "env":
                names.add(m)
                todo.append(m)
    return [f"tools/{n}.py" for n in sorted(names)]


def digest(cmd: str, cwd: Path, deps: list[str], scope: list[str] | None = None) -> str:
    h = hashlib.sha256(cmd.encode())
    h.update(str(cwd.relative_to(ROOT)).encode())
    if scope is None:
        _digest_tree(cwd, h)
    rel = str(cwd.relative_to(ROOT))
    # from chapter 9 on, every lab runs programs through the course assembler and simulator
    tools = [] if re.match(r"labs/c0[1-8]_", rel) else ["tools/rvasm.py", "tools/rvsim.py"]
    tools += [t for t in _course_tools(rel, cmd) if t not in tools]
    tools += EXTRA_SOURCES.get(rel, [])           # … and some directories build on the RTL / software of earlier ones
    for extra in ["labs/common.mk", *tools, *deps, *(scope or [])]:
        for p in sorted(ROOT.glob(extra)):
            if p.is_dir():
                _digest_tree(p, h)
            elif p.is_file():
                h.update(p.read_bytes())
    return h.hexdigest()[:24]


def clean(text: str) -> str:
    text = ANSI.sub("", text).replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace(str(ROOT) + "/", "").replace(str(ROOT), ".")
    text = re.sub(r"/(?:private/)?(?:tmp|var/folders)/\S+/", "/tmp/…/", text)
    return "\n".join(line.rstrip() for line in text.split("\n")).strip("\n")


def run(cmd: str, cwd: str = ".", deps: list[str] | None = None, timeout: int = 1800, save: list[str] | None = None,
        scope: list[str] | None = None) -> Result:
    """Run `cmd` through /bin/sh in `cwd` (relative to the project root).

    The cache key covers the files of `cwd` plus `deps` (globs from the project root); with
    `scope` it covers only those globs — for commands run from a large folder.
    `save` lists output files (relative to `cwd`) to snapshot with the result.
    """
    folder = (ROOT / cwd).resolve()
    save = save or []
    key = digest(cmd + "\0" + "\0".join(save), folder, deps or [], scope)
    slot = CACHE / f"{key}.json"
    snaps = {name: CACHE / key / name.replace("/", "__") for name in save}
    if slot.exists() and all(p.exists() for p in snaps.values()) and not FRESH:
        d = json.loads(slot.read_text(encoding="utf-8"))
        STATS["hit"] += 1
        LOG.append({"cwd": cwd, "cmd": cmd, "rc": d["rc"], "secs": d["secs"], "cached": True})
        return Result(d["out"], d["rc"], d["secs"], True, snaps)
    t0 = time.time()
    try:
        # stderr is folded into stdout so the page shows the lines in terminal order
        p = subprocess.run(cmd, shell=True, cwd=folder, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout, stdin=subprocess.DEVNULL)
        out, rc = p.stdout.decode("utf-8", "replace"), p.returncode
    except subprocess.TimeoutExpired:
        out, rc = f"(超时：{timeout}s)", 124
    secs = round(time.time() - t0, 2)
    res = Result(clean(out), rc, secs, False)
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, snap in snaps.items():
        if (folder / name).exists():
            snap.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / name, snap)
            res.files[name] = snap
    slot.write_text(json.dumps({"cmd": cmd, "cwd": cwd, "out": res.out, "rc": rc, "secs": secs}, ensure_ascii=False), encoding="utf-8")
    STATS["run"] += 1
    STATS["secs"] += secs
    LOG.append({"cwd": cwd, "cmd": cmd, "rc": rc, "secs": secs, "cached": False})
    return res
