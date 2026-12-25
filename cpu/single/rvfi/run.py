"""用官方社区的形式验证环境 riscv-formal 检查 core_single（make rvformal 调用）。

  python3 rvfi/run.py --install                 下载 riscv-formal（固定的一个版本，约 1 MB），放进课程目录的 .tools/
  python3 rvfi/run.py --files "a.sv …"          生成并运行全部检查：每条指令一项，外加几项指令之间的
      [--only insn_lw,reg] [--jobs 2] [--misaligned] [--careless]

riscv-formal 的规范（insns/ 里每条指令一个文件）是别人写的，和我们的 rv_spec.sv 互不相干，所以这是一次独立的复核。
"""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

COMMIT = "c992aa61fdfe0846c5ed90324c596202a1c69b76"               # 2026-07-15
URL = f"https://codeload.github.com/YosysHQ/riscv-formal/tar.gz/{COMMIT}"
DIGEST = "2995ce6ebd9d5afdfc692822fbbf7565dfead02c0d94f658e0bfe984261c2ce6"
HOME = ROOT / ".tools" / f"riscv-formal-{COMMIT[:7]}"
NAME = "ours"                                                     # 我们这颗核在 cores/ 下面的名字

CONFIG = """[options]
isa rv32i

[depth]
insn            4
reg       2     6
pc_fwd    2     6
pc_bwd    2     6
unique    1  2  6
causal    2     6
cover     1     5

[defines]
{defines}

[verilog-files]
{files}

[cover]
always @* if (!reset) cover (channel[0].cnt_insns == 3);
"""


def digest(root: Path) -> str:
    """用到的文件的指纹：路径和内容一起算。压缩包本身每次可能不同，里面的文件不会。"""
    h = hashlib.sha256()
    for p in sorted([*root.glob("checks/*"), *root.glob("insns/*")]):
        h.update(p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes())
    return h.hexdigest()


def install() -> None:
    if HOME.exists() and digest(HOME) == DIGEST:
        print(f"已经装好：{HOME.relative_to(ROOT)}")
        return
    print(f"下载 {URL}")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    data = opener.open(URL, timeout=120).read()
    tmp = HOME.with_name(HOME.name + ".part")
    shutil.rmtree(tmp, ignore_errors=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t.getmembers():
            parts = Path(m.name).parts[1:]
            if m.isfile() and len(parts) == 2 and parts[0] in ("checks", "insns") and ".." not in parts:
                (tmp / parts[0]).mkdir(parents=True, exist_ok=True)
                (tmp / parts[0] / parts[1]).write_bytes(t.extractfile(m).read())
    got = digest(tmp)
    if got != DIGEST:
        shutil.rmtree(tmp)
        sys.exit(f"内容和登记的不一样，没有使用它：\n  得到 {got}\n  应为 {DIGEST}")
    shutil.rmtree(HOME, ignore_errors=True)
    tmp.replace(HOME)
    print(f"完成：{HOME.relative_to(ROOT)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--files", default="")
    ap.add_argument("--only", default="")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--misaligned", action="store_true")
    ap.add_argument("--careless", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    if a.install:
        install()
        return 0
    if not HOME.exists():
        sys.exit("还没有 riscv-formal。先运行 python3 rvfi/run.py --install")
    # riscv-formal 要求处理器放在 cores/<名字>/ 里，从那里往上两级是它自己的根目录
    base = Path("build/rvformal").resolve()
    core = base / "cores" / NAME
    shutil.rmtree(core, ignore_errors=True)
    core.mkdir(parents=True)
    for d in ("checks", "insns"):
        link = base / d
        if not link.exists():
            link.symlink_to(HOME / d)
    files = "\n".join(str(Path(f).resolve()) for f in [*a.files.split(), HERE / "wrapper.sv"])
    (core / "checks.cfg").write_text(CONFIG.format(files=files, defines="`define MISALIGNED" if a.misaligned else "`define CARELESS" if a.careless else ""))
    p = subprocess.run([sys.executable, "-B", str(HOME / "checks/genchecks.py")], cwd=core, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(p.stdout)
    want = a.only.split(",") if a.only else []
    todo = [s for s in sorted((core / "checks").glob("*.sby")) if not want or any(s.stem.startswith(w) for w in want)]

    def one(s: Path) -> tuple[str, bool, float, str]:
        t = time.time()
        q = subprocess.run(["sby", "-f", s.name], cwd=s.parent, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        # 这些任务里写着 expect pass,fail，两种结果退出码都是 0，所以要读结论，不能看退出码
        done = re.search(r"DONE \((\w+)", q.stdout)
        return s.stem, bool(done) and done.group(1) == "PASS", time.time() - t, q.stdout
    t0 = time.time()
    with ThreadPoolExecutor(a.jobs) as pool:
        got = list(pool.map(one, todo))
    bad = [(n, out) for n, ok, _, out in got if not ok]
    for n, out in bad:
        why = re.search(r"failed assertion .*? at (\S+?):(\d+)", out)
        text = (core / "checks" / n / "src" / why.group(1)).read_text().split("\n")[int(why.group(2)) - 1].strip() if why else ""
        print(f"FAIL  {n}" + (f"：{text}" if text else ""))
        if a.verbose:
            print(out[-1500:])
    insns = sum(n.startswith("insn_") for n, *_ in got)
    print(f"{'FAIL' if bad else 'PASS'}  riscv-formal：{insns} 项单条指令的检查，{len(got) - insns} 项指令之间的检查，"
          + (f"{len(bad)} 项没有通过" if bad else "全部通过") + f"（{time.time() - t0:.0f} s）")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
