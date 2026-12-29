"""运行书稿里引用的命令，并缓存它们的输出。

缓存键覆盖命令本身和它所在目录的全部源文件（外加 src/deps.py 登记的、以及 deps= 写明的文件），
所以只要源文件变了，页面里的输出就会重新跑出来；没变就直接用缓存。
build/、obj_dir/、波形文件之类的产物不计入。命令生成的波形等文件用 save= 存一份快照，
后面的命令再改写同名文件，也不会影响已经画好的图。

几个进程可以同时构建不同的章：同一个目录里的命令用文件锁排队，不会互相踩 build/。
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from env import ROOT, tool_env  # noqa: E402

CACHE = ROOT / "build" / "cache"
LOCKS = ROOT / "build" / "locks"
SKIP_DIRS = {"build", "obj_dir", "__pycache__", "work", "sim_build", "runs", "pics", "node_modules", ".sby"}
SKIP_SUFFIX = {".vcd", ".fst", ".vvp", ".log", ".pyc", ".o", ".d", ".png", ".jpg", ".gds", ".elf"}
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
STATS = {"hit": 0, "run": 0, "secs": 0.0}
FRESH = False                       # build.py --fresh
LOG: list[dict] = []                # 本次构建用到的每条命令，写进 build/report.json
_digests: dict[tuple[str, int, int], bytes] = {}
@dataclass
class Result:
    out: str
    rc: int
    secs: float
    cached: bool
    files: dict[str, Path] = field(default_factory=dict)
    slot: Path | None = None

    def forget(self) -> None:
        """结果不合要求（多半是别的文件还没准备好）：不留缓存，下次重新运行。"""
        if self.slot:
            self.slot.unlink(missing_ok=True)


def _dep_table() -> dict[str, list[str]]:
    try:
        import deps                 # src/deps.py：目录 → 它还依赖哪些文件（glob，相对课程根目录）
        return deps.DEPS
    except ImportError:
        return {}


def _file_digest(p: Path) -> bytes:
    st = p.stat()
    key = (str(p), st.st_mtime_ns, st.st_size)
    if key not in _digests:
        _digests[key] = hashlib.sha256(p.read_bytes()).digest()
    return _digests[key]


def _digest_tree(folder: Path, h, skip: set[str]) -> None:
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if any(part in skip or part.startswith(".") for part in rel.parts):
            continue
        if p.is_file() and p.suffix not in SKIP_SUFFIX:
            h.update(str(rel).encode())
            h.update(_file_digest(p))


def _course_tools(texts: list[str]) -> list[str]:
    """命令和 Makefile 里点名的 tools/*.py，以及它们互相 import 的那些。"""
    have = {p.stem for p in (ROOT / "tools").glob("*.py") if not p.stem.startswith("setup")}      # 安装脚本和输出无关
    names = {m for t in texts for m in re.findall(r"\b(\w+)\.py\b", t)} & have
    todo = list(names)
    while todo:
        src = (ROOT / "tools" / f"{todo.pop()}.py").read_text(encoding="utf-8")
        for m in re.findall(r"^\s*(?:from|import)\s+(\w+)", src, re.M):
            if m in have and m not in names and m != "env":
                names.add(m)
                todo.append(m)
    return [f"tools/{n}.py" for n in sorted(names)]


def digest(cmd: str, cwd: Path, deps: list[str], scope: list[str] | None = None) -> str:
    h = hashlib.sha256(cmd.encode())
    ver = ROOT / ".tools" / "oss-cad-suite" / "VERSION"            # 换了工具版本，全部输出都要重新量
    if ver.is_file():
        h.update(ver.read_bytes())
    rel = str(cwd.relative_to(ROOT))
    h.update(rel.encode())
    # 练习目录是留给读者改的：只有真的用到练习的命令才把它算进去
    skip = SKIP_DIRS if re.search(r"\bex[-/]|\bsol/|SOL=", cmd) else SKIP_DIRS | {"ex", "sol"}
    if scope is None:
        _digest_tree(cwd, h, skip)
    texts = [cmd]
    mk = cwd / "Makefile"
    if mk.is_file():
        texts.append(mk.read_text(encoding="utf-8"))
        for inc in re.findall(r"^include\s+(\S+)", texts[-1], re.M):
            q = (cwd / inc).resolve()
            if q.is_file():
                texts.append(q.read_text(encoding="utf-8"))
                h.update(_file_digest(q))
    extra = _course_tools(texts) + (_dep_table().get(rel, []) if scope is None else []) + deps + (scope or [])
    for pat in extra:
        hits = sorted(ROOT.glob(pat))
        if pat.rsplit("/", 1)[-1] not in SKIP_DIRS:              # 写 cpu/bench/* 的时候，不要把里面的 build/ 也算进来
            hits = [p for p in hits if not (p.name in SKIP_DIRS and p.is_dir())]
        if not hits and pat in deps + (scope or []):
            raise FileNotFoundError(f"deps= 或者 scope= 里的 {pat} 一个文件都没匹配到")
        for p in hits:
            if p.is_dir():
                _digest_tree(p, h, SKIP_DIRS)
            elif p.is_file():
                name = str(p.relative_to(ROOT))
                h.update(name.encode())
                h.update(_file_digest(p))
    return h.hexdigest()[:24]


def clean(text: str) -> str:
    text = ANSI.sub("", text).replace("\r\n", "\n")
    text = "\n".join(line.rsplit("\r", 1)[-1] for line in text.split("\n"))      # 进度条只留最后一次的样子
    text = text.replace(str(ROOT) + "/", "").replace(str(ROOT), ".")
    text = re.sub(r"/(?:private/)?(?:tmp|var/folders)/\S+/", "/tmp/…/", text)
    return "\n".join(line.rstrip() for line in text.split("\n")).strip("\n")


@contextmanager
def locked(name: str):
    LOCKS.mkdir(parents=True, exist_ok=True)
    with open(LOCKS / (name.replace("/", "_") + ".lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _load(slot: Path, snaps: dict[str, Path], cwd: str, cmd: str) -> Result | None:
    if not slot.exists() or not all(p.exists() for p in snaps.values()):
        return None
    d = json.loads(slot.read_text(encoding="utf-8"))
    STATS["hit"] += 1
    LOG.append({"cwd": cwd, "cmd": cmd, "rc": d["rc"], "secs": d["secs"], "cached": True})
    return Result(d["out"], d["rc"], d["secs"], True, snaps, slot)


def run(cmd: str, cwd: str = ".", deps: list[str] | None = None, timeout: int = 3600, save: list[str] | None = None,
        scope: list[str] | None = None) -> Result:
    """在 cwd（相对课程根目录）里用 /bin/sh 运行 cmd。save 列出要留快照的产物（相对 cwd）。"""
    folder = (ROOT / cwd).resolve()
    save = save or []
    key = digest(cmd + "\0" + "\0".join(save), folder, deps or [], scope)
    slot = CACHE / f"{key}.json"
    snaps = {name: CACHE / key / name.replace("/", "__") for name in save}
    if not FRESH:
        hit = _load(slot, snaps, cwd, cmd)
        if hit:
            return hit
    with locked(cwd):
        if not FRESH:                       # 排队的时候，别的进程可能已经跑过了
            hit = _load(slot, snaps, cwd, cmd)
            if hit:
                return hit
        t0 = time.time()
        env = tool_env()
        env["COURSE_BOOK"] = "1"
        p = subprocess.Popen(cmd, shell=True, cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            out, rc = p.communicate(timeout=timeout)[0].decode("utf-8", "replace"), p.returncode
        except BaseException as e:                                 # 超时或者 Ctrl-C：连它启动的那些程序一起结束，不然它们会在后台一直跑下去
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait()
            if not isinstance(e, subprocess.TimeoutExpired):
                raise
            out, rc = f"（超时：{timeout} s）", 124
        secs = round(time.time() - t0, 2)
        res = Result(clean(out), rc, secs, False, slot=slot)
        CACHE.mkdir(parents=True, exist_ok=True)
        for name, snap in snaps.items():
            if (folder / name).exists():
                snap.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(folder / name, snap)
                res.files[name] = snap
        tmp = slot.with_suffix(".tmp")
        tmp.write_text(json.dumps({"cmd": cmd, "cwd": cwd, "out": res.out, "rc": rc, "secs": secs}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(slot)
    STATS["run"] += 1
    STATS["secs"] += secs
    LOG.append({"cwd": cwd, "cmd": cmd, "rc": rc, "secs": secs, "cached": False})
    return res
