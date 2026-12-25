"""下载 55 nm 的 ICsprout55 开源 PDK 的一部分到 .tools/pdk/icsprout55/（下载约 190 MB，解开约 360 MB）。

    python3 tools/setup.py --ics55
"""
from __future__ import annotations

import datetime
import hashlib
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools"

# ICsprout55（ICS55）是浙江创芯的 55 nm 开源 PDK
# 两个发布附件，都钉在固定的版本上并校验 sha256：
#   源码包（约 7 MB）：9T 标准单元的 LEF、CDL（晶体管网表）、Verilog、单元清单、工艺 LEF、许可证
#   SVT 单元的 NLDM 时序库（约 177 MB，16 个工艺角）：只解出其中 3 个工艺角（每个约 115 MB）
ICS55_DEST = DEST / "pdk" / "icsprout55"
ICS55_REPO = "openecos-projects/icsprout55-pdk"
ICS55_ASSETS = [   # 发布标签, 文件名, sha256
    ("v2-2026.10.28-r1", "icsprout55-pdk-v2-2026.10.28-r1.tar.gz",
     "a2ef3c1e4c8fd5b57a80c350c68aff9ac8319ad5df92fa98608efd02d81a3e4d"),
    ("v2-2026.10.28", "ICsprout55_SC9T_BASIC_SVT_liberty_nldm.tar.bz2",
     "8ce6157b70e9e85e03b66525ed2fd3a88f630393483b40d3799555cb869c125c"),   # 与仓库 release-assets.sha256 一致
]
ICS55_CORNERS = ["tt_v1p2_25c", "ss_v1p08_125c", "ff_v1p32_-40c"]
ICS55_SRC_KEEP = ("LICENSE", "README.md", "IP/STD_cell/ICsprout55_SC9T_BASIC_SVT/", "prtech/techLEF/N551P6M.lef")


def main(check: bool = False) -> None:
    arc_dir = ICS55_DEST / "_archives"
    libs = [ICS55_DEST / "liberty" / f"ICsprout55_9TSVT_{c}_basic_nldm.lib" for c in ICS55_CORNERS]
    print(f"ICsprout55：2 个发布附件（约 190 MB），解出到 {ICS55_DEST.relative_to(ROOT)}/（约 360 MB）")
    for tag, name, _ in ICS55_ASSETS:
        print(f"  https://github.com/{ICS55_REPO}/releases/download/{tag}/{name}")
    if check:
        return
    done = all(p.exists() for p in libs) and (ICS55_DEST / "LICENSE").exists()
    if done:
        print("  已经解好了；要重新下载，先删除这个目录。")
        return
    arc_dir.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for tag, name, sha in ICS55_ASSETS:
        dest = arc_dir / name
        if not dest.exists():
            part = dest.with_name(name + ".part")
            req = urllib.request.Request(f"https://github.com/{ICS55_REPO}/releases/download/{tag}/{name}",
                                         headers={"User-Agent": "svlab-setup"})
            print(f"  下载  {name}")
            with opener.open(req, timeout=1800) as resp, open(part, "wb") as out:
                shutil.copyfileobj(resp, out, 1 << 20)
            part.replace(dest)
        h = hashlib.sha256()
        with open(dest, "rb") as f:
            while chunk := f.read(1 << 20):
                h.update(chunk)
        if h.hexdigest() != sha:
            dest.unlink()
            sys.exit(f"{name} 的 sha256 不对（{h.hexdigest()}），已删除；请重跑。")
        print(f"  校验  {name}：sha256 正确")
    safe = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}       # 旧一点的 Python（macOS 自带的 3.9.6）没有这个参数
    # 源码包：只取需要的文件；成员名去掉第一级目录，按仓库里的相对路径存放
    with tarfile.open(arc_dir / ICS55_ASSETS[0][1]) as tar:
        for m in tar.getmembers():
            rel = m.name.split("/", 1)[1] if "/" in m.name else ""
            if m.isfile() and rel.startswith(ICS55_SRC_KEEP):
                m.name = rel
                tar.extract(m, ICS55_DEST, **safe)
    # 时序库：只取三个工艺角
    want = {f"liberty/{p.name}" for p in libs}
    with tarfile.open(arc_dir / ICS55_ASSETS[1][1], "r:bz2") as tar:
        for m in tar:
            if m.isfile() and m.name in want:
                print(f"  解出  {m.name}（{m.size / 2**20:.0f} MB）")
                tar.extract(m, ICS55_DEST, **safe)
    shutil.rmtree(arc_dir)
    lines = ["ICsprout55（ICS55）开源 PDK 的一部分，由 python3 tools/setup.py --ics55 下载（只读数据，不要执行）。",
             f"写本文件的日期：{datetime.date.today().isoformat()}", f"仓库 https://github.com/{ICS55_REPO}（Apache-2.0）"]
    lines += [f"  发布 {tag}：{name}，sha256 {sha}" for tag, name, sha in ICS55_ASSETS]
    lines += ["", "注意：ICS55 目前是预览版，仓库明确禁止用于任何商业量产流片。", "", "文件和字节数："]
    lines += [f"  {p.stat().st_size:>11}  {p.relative_to(ICS55_DEST)}" for p in sorted(ICS55_DEST.rglob("*")) if p.is_file()]
    (ICS55_DEST / "SOURCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"完成；来源和文件清单见 {(ICS55_DEST / 'SOURCE.txt').relative_to(ROOT)}")


if __name__ == "__main__":
    main("--check" in sys.argv)
