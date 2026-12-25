"""下载 IHP SG13G2（130 nm）开源 PDK 的一小部分到 .tools/pdk/ihp_sg13g2/（约 7 MB）。

    python3 tools/setup_ihp.py            下载；已经有的文件不重复下
    python3 tools/setup_ihp.py --check    只列出要下载什么

“综合到标准单元”一章用它做第三个工艺：三个工艺角的时序库、单元的外形（LEF）、晶体管网表、Verilog 模型，
以及 30 种 SRAM 硬宏的数据手册（每种一份文本，里面有面积和读出时间）。
全部来自 github.com/IHP-GmbH/IHP-Open-PDK 的 v.0.4.0，钉在固定的提交上，许可证是 Apache-2.0。
"""
from __future__ import annotations

import datetime
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools" / "pdk" / "ihp_sg13g2"
REPO, SHA, TAG, DATE = "IHP-GmbH/IHP-Open-PDK", "266cbed6138836b16a0e19f3728d1f515007870a", "v.0.4.0", "2026-11-19"
CELL, SRAM = "ihp-sg13g2/libs.ref/sg13g2_stdcell", "ihp-sg13g2/libs.ref/sg13g2_sram"
CORNERS = ["typ_1p20V_25C", "slow_1p08V_125C", "fast_1p32V_m40C"]
SRAMS = ["1P_64x16_c2", "1P_64x64_c2_bm_bist", "1P_256x8_c3_bm_bist", "1P_256x16_c2_bm_bist", "1P_256x32_c2_bm_bist", "1P_256x48_c2_bm_bist",
         "1P_256x64_c2_bm_bist", "1P_512x8_c3_bm_bist", "1P_512x16_c2_bm_bist", "1P_512x32_c2_bm_bist", "1P_512x64_c2_bm_bist", "1P_1024x8_c2_bm_bist",
         "1P_1024x16_c2_bm_bist", "1P_1024x32_c2_bm_bist", "1P_1024x64_c2_bm_bist", "1P_2048x32_c2_bm_bist", "1P_2048x64_c2_bm_bist",
         "1P_4096x8_c3_bm_bist", "1P_4096x16_c3_bm_bist", "1P_8192x32_c4", "2P_64x22_c2_bm_bist", "2P_64x32_c2", "2P_256x8_c2_bm_bist",
         "2P_256x16_c2_bm_bist", "2P_256x32_c2_bm_bist", "2P_512x8_c2_bm_bist", "2P_512x16_c2_bm_bist", "2P_512x32_c2_bm_bist",
         "2P_1024x16_c2_bm_bist", "2P_1024x32_c2_bm_bist"]


def files() -> list[tuple[str, str]]:
    """(仓库里的路径, 本地的相对路径)"""
    out = [("LICENSE", "LICENSE")]
    out += [(f"{CELL}/lib/sg13g2_stdcell_{c}.lib", f"lib/sg13g2_stdcell_{c}.lib") for c in CORNERS]
    for d, names in (("lef", ["sg13g2_stdcell.lef", "sg13g2_tech.lef"]), ("spice", ["sg13g2_stdcell.spice"]),
                     ("verilog", ["sg13g2_stdcell.v", "sg13g2_udp.v"]), ("doc", ["sg13g2_stdcell.celllist"])):
        out += [(f"{CELL}/{d}/{n}", f"{d}/{n}") for n in names]
    out += [(f"{SRAM}/doc/RM_IHPSG13_{s}.txt", f"sram/RM_IHPSG13_{s}.txt") for s in SRAMS]
    return out


def main(check: bool = False) -> None:
    todo = files()
    print(f"IHP SG13G2 {TAG}：{len(todo)} 个文件 → {DEST.relative_to(ROOT)}/")
    if check:
        for rel, _ in todo:
            print(f"  https://raw.githubusercontent.com/{REPO}/{SHA}/{rel}")
        return
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # 不走代理，直连 GitHub
    failed = fresh = 0
    for rel, loc in todo:
        dest = DEST / loc
        if dest.exists() and dest.stat().st_size > 0:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        try:
            req = urllib.request.Request(f"https://raw.githubusercontent.com/{REPO}/{SHA}/{rel}", headers={"User-Agent": "svlab-setup"})
            with opener.open(req, timeout=300) as resp, open(part, "wb") as out:
                shutil.copyfileobj(resp, out, 1 << 20)
                if resp.length:                       # 还有没收到的字节：连接断了，半截的文件不能要
                    raise OSError(f"中途断了，还差 {resp.length} 字节")
            part.replace(dest)
            fresh += 1
            print(f"  下载  {loc}（{dest.stat().st_size:,} 字节）")
        except OSError as e:
            failed += 1
            part.unlink(missing_ok=True)
            print(f"  失败  {loc}：{e}")
    lines = ["IHP SG13G2 开源 PDK 的一小部分，由 python3 tools/setup_ihp.py 下载（只读数据，不要执行）。",
             f"写本文件的日期：{datetime.date.today().isoformat()}",
             f"仓库 https://github.com/{REPO}（Apache-2.0），标签 {TAG}（{DATE}），提交 {SHA}", "", "文件（相对本目录）、字节数、仓库里的路径："]
    lines += [f"  {(DEST / loc).stat().st_size if (DEST / loc).exists() else '缺失':>10}  {loc}  ← {rel}" for rel, loc in todo]
    (DEST / "SOURCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if failed:
        sys.exit(f"{failed} 个文件下载失败；重新运行本命令，只会补缺的文件。")
    print(f"完成：新下载 {fresh} 个，来源和清单见 {(DEST / 'SOURCE.txt').relative_to(ROOT)}")


if __name__ == "__main__":
    main("--check" in sys.argv)
