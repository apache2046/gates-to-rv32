#!/usr/bin/env python3
"""下载 sky130 的晶体管模型和十几个标准单元的晶体管级网表，放进 .tools/pdk/sky130_spice/（约 13 MB）。

    python3 tools/setup_spice.py            下载（已有的文件跳过，断了重跑只补缺的）
    python3 tools/setup_spice.py --check    只列出要下载什么

只取“晶体管级仿真”和“功耗”两章要用的几样，全部钉在固定的提交上，都是 Apache-2.0：

  1. 晶体管模型：标准单元用的两种管子 nfet_01v8、pfet_01v8_hvt，五个工艺角各一份；另加 SRAM 位元专用的三种管子。
     来自 fossi-foundation 维护的 sky130_fd_pr。完整的模型库还有几十种器件，加起来上百 MB，这里用不到。
  2. 标准单元的提取网表：代工厂用版图提取工具（Calibre xRC）从版图里量出来的，带连线电阻、寄生电容和真实的扩散区尺寸。
     来自 google 的 sky130_fd_sc_hd 仓库的 new-spice 分支。主分支里也有 .spice，但那里只有管子，没有寄生。
  3. SRAM 的 6 管位元：sky130_fd_bd_sram。

下载完再生成五个小文件 models_tt.spice、models_ss.spice …：每个把一个工艺角要用的模型 include 到一起，仿真时只要包含它一个。
仿真器 ngspice 不在这里装：macOS 用 brew install ngspice，Ubuntu 用 sudo apt install ngspice。
"""
from __future__ import annotations

import datetime
import re
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools" / "pdk" / "sky130_spice"
REPOS = {   # 键: (仓库, 提交, 提交日期, 放在哪个子目录)
    "pr": ("fossi-foundation/skywater-pdk-libs-sky130_fd_pr", "29b55153fd9f4badef05a02667184b81789d1f61", "2026-11-03", "models"),
    "hd": ("google/skywater-pdk-libs-sky130_fd_sc_hd", "8e9775df6efc143d223a4048b44705bf5029d5e5", "2020-09-03", "cells"),
    "sram": ("google/skywater-pdk-libs-sky130_fd_bd_sram", "be33adbcf188fdeab5c061699847d9d440f7a084", "2021-10-20", "sram"),
}
# t 典型，s 慢，f 快。sf 和 fs 是一种管子快、另一种慢；哪个字母指哪种管子，各家习惯不同，量过电流才算数：这套模型的 sf 是 N 快 P 慢
CORNERS = ["tt", "ss", "ff", "sf", "fs"]
FETS = ["nfet_01v8", "pfet_01v8_hvt"]               # 高密度标准单元库只用这两种：普通阈值的 N 管，高阈值的 P 管
SRAM_FETS = ["special_nfet_latch", "special_nfet_pass", "special_pfet_latch"]
CELLS = ["inv_1", "inv_2", "inv_4", "inv_8", "buf_1", "nand2_1", "nand3_1", "nand4_1", "nor2_1", "nor3_1", "nor4_1", "dfxtp_1", "dlclkp_1"]
P = "sky130_fd_pr__"


def files() -> list[tuple[str, str]]:
    """(仓库键, 仓库里的相对路径)；本地按同样的相对路径存放。"""
    out = [("pr", "LICENSE")]
    for f in FETS:
        out += [("pr", f"cells/{f}/{P}{f}__{c}.pm3.spice") for c in CORNERS] + [("pr", f"cells/{f}/{P}{f}__mismatch.corner.spice")]
    for f in SRAM_FETS:
        out += [("pr", f"cells/{f}/{P}{f}.pm3.spice"), ("pr", f"cells/{f}/{P}{f}__mismatch.corner.spice")]
    out += [("pr", f"models/corners/{c}/specialized_cells.spice") for c in CORNERS]
    out += [("hd", "LICENSE")]
    for c in CELLS:
        base = f"cells/{c.rsplit('_', 1)[0]}/sky130_fd_sc_hd__{c}"
        out += [("hd", f"{base}.{ext}") for ext in ("spice", "pex.spice", "pxi.spice")]
    out += [("sram", "LICENSE"), ("sram", "cells/sram_sp_cell_opt1/sky130_fd_bd_sram__sram_sp_cell_opt1.spice")]
    return out


def local(repo: str, rel: str) -> Path:
    return DEST / REPOS[repo][3] / rel


def url(repo: str, rel: str) -> str:
    return f"https://raw.githubusercontent.com/{REPOS[repo][0]}/{REPOS[repo][1]}/{rel}"


def fetch(repo: str, rel: str, opener) -> str:
    dest = local(repo, rel)
    if dest.exists() and dest.stat().st_size > 0:
        return "已有"
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    try:
        req = urllib.request.Request(url(repo, rel), headers={"User-Agent": "svlab-setup"})
        with opener.open(req, timeout=300) as resp, open(part, "wb") as out:
            shutil.copyfileobj(resp, out, 1 << 20)
            if resp.length:                       # 还有没收到的字节：连接断了，半截的文件不能要
                raise OSError(f"中途断了，还差 {resp.length} 字节")
        part.replace(dest)
        return "下载"
    except OSError as e:
        part.unlink(missing_ok=True)
        return f"失败：{e}"


def glue(corner: str) -> str:
    """一个工艺角要用的全部模型。SRAM 管子的角参数在 specialized_cells.spice 里，那个文件还会去 include 用不到的器件，所以只抄参数。"""
    spec = local("pr", f"models/corners/{corner}/specialized_cells.spice").read_text(encoding="utf-8")
    keep = [t for t in spec.splitlines() if re.match(r"\+ " + P + r"special_(nfet_latch|nfet_pass|pfet_latch)__\S+ = ", t)]
    inc = [f"models/cells/{f}/{P}{f}__{x}.spice" for f in FETS for x in ("mismatch.corner", f"{corner}.pm3")]
    inc += [f"models/cells/{f}/{P}{f}{x}.spice" for f in SRAM_FETS for x in ("__mismatch.corner", ".pm3")]
    return "\n".join([
        f"* sky130 工艺角 {corner}：由 tools/setup_spice.py 生成，把这个角要用的模型 include 到一起",
        "* 尺寸一律以微米为单位（w=0.65 就是 0.65 um）",
        ".option scale=1.0u",
        "* 1 = 给每只管子加上随机的失配（蒙特卡洛用），0 = 不加",
        ".param mc_mm_switch=0",
        *[f".param {P}{f}__dlc_rotweak=0" for f in SRAM_FETS],
        ".param", *keep,
        *[f'.include "{x}"' for x in inc], ""])


def main(check: bool = False) -> None:
    todo = files()
    print(f"sky130 晶体管模型和提取网表：{len(todo)} 个文件 → {DEST.relative_to(ROOT)}/")
    if check:
        for repo, rel in todo:
            print(f"  {url(repo, rel)}")
        return
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))       # 不走代理，直连 GitHub
    bad = 0
    for repo, rel in todo:
        how = fetch(repo, rel, opener)
        size = f"（{local(repo, rel).stat().st_size:,} 字节）" if local(repo, rel).exists() else ""
        print(f"  {how}  {rel}{size}", flush=True)
        bad += how.startswith("失败")
    if bad:
        sys.exit(f"{bad} 个文件下载失败；重跑本命令会只补缺的文件。")
    for c in CORNERS:
        (DEST / f"models_{c}.spice").write_text(glue(c), encoding="utf-8")
    lines = ["sky130 的晶体管模型和提取网表的一部分，由 python3 tools/setup_spice.py 下载（只读数据，不要执行）。",
             "models_*.spice 是下载之后生成的，其余与仓库里的文件逐字节相同。许可证都是 Apache-2.0，原文见各目录的 LICENSE。",
             f"写本文件的日期：{datetime.date.today().isoformat()}", ""]
    for name, sha, date, sub in REPOS.values():
        lines += [f"{sub}/  来自 https://github.com/{name}", f"  提交 {sha}（{date}）"]
    lines += ["", "文件（相对本目录）和字节数："]
    lines += [f"  {local(r, p).stat().st_size:>10}  {local(r, p).relative_to(DEST)}" for r, p in todo]
    (DEST / "SOURCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    total = sum(local(r, p).stat().st_size for r, p in todo)
    print(f"完成：{total / 1e6:.1f} MB；来源和文件清单见 {(DEST / 'SOURCE.txt').relative_to(ROOT)}")
    if not shutil.which("ngspice"):
        print("还没有找到 ngspice：macOS 运行 brew install ngspice，Ubuntu 运行 sudo apt install ngspice")


if __name__ == "__main__":
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__)
    else:
        main("--check" in sys.argv)
