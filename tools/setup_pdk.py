"""下载 SkyWater sky130 标准单元库的一小部分到 .tools/pdk/sky130_fd_sc_hd/（约 40 MB）。

    python3 tools/setup.py --pdk

三个工艺角的 Liberty（.lib，各约 12 MB）和十几个单元的 LEF / SPICE / Verilog 模型。文件清单写死在下面，并钉在固定的提交上，
每个读者拿到的都一样。单元视图来自 google/skywater-pdk-libs-sky130_fd_sc_hd；这个仓库只有拆成每单元 JSON 的时序数据，
没有拼好的 .lib，所以 .lib 取自 efabless 的同名分叉。两者都是 Apache-2.0。
另外从 efabless/sky130_sram_macros（OpenRAM 生成的 SRAM 硬宏，Apache-2.0）取两个宏的外形、配置和时序模型。
"""
from __future__ import annotations

import datetime
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools"

PDK_DEST = DEST / "pdk" / "sky130_fd_sc_hd"
SRAM_DEST = DEST / "pdk" / "sky130_sram_macros"
PDK_REPOS = {   # 仓库, 提交, 提交日期
    "google": ("google/skywater-pdk-libs-sky130_fd_sc_hd", "ac7fb61f06e6470b94e8afdf7c25268f62fbd7b1",
               "2020-11-10"),
    "efabless": ("efabless/skywater-pdk-libs-sky130_fd_sc_hd", "5a42fd01a0eeb2338340438443c7062e198d97a4",
                 "2024-12-11"),
    "sram": ("efabless/sky130_sram_macros", "ebfbf5775c8cd433ad38a4d825e46c2275231511", "2024-10-29"),
}
SRAM_MACROS = ["sky130_sram_1kbyte_1rw1r_32x256_8", "sky130_sram_2kbyte_1rw1r_32x512_8"]
PDK_CORNERS = ["tt_025C_1v80", "ss_100C_1v60", "ff_n40C_1v95"]
PDK_CELLS = ["inv_1", "nand2_1", "nor2_1", "xor2_1", "mux2_1", "dfxtp_1", "dfrtp_1", "dfstp_1", "edfxtp_1",
             "sdfxtp_1", "dlxtp_1", "dlclkp_1", "buf_1", "clkbuf_1", "fa_1", "tapvpwrvgnd_1", "fill_1", "decap_3"]


def pdk_files() -> list[tuple[str, str]]:
    """(仓库键, 仓库里的相对路径)；本地按同样的相对路径存放。"""
    files = [("google", "LICENSE")]
    files += [("efabless", f"timing/sky130_fd_sc_hd__{c}.lib") for c in PDK_CORNERS]
    for cell in PDK_CELLS:
        fn = cell.rsplit("_", 1)[0]
        d = f"cells/{fn}/sky130_fd_sc_hd__"
        files += [("google", f"{d}{cell}.lef"), ("google", f"{d}{cell}.spice"), ("google", f"{d}{cell}.v"),
                  ("google", f"{d}{fn}.v"), ("google", f"{d}{fn}.behavioral.v")]   # _1.v 依次 include 这两个
    files += [("sram", "LICENSE")]
    for m in SRAM_MACROS:
        files += [("sram", f"{m}/{m}.lef"), ("sram", f"{m}/{m}.py")]          # .py 是 OpenRAM 的配置，只当文本读
    m = SRAM_MACROS[0]
    files += [("sram", f"{m}/{m}_TT_1p8V_25C.lib"), ("sram", f"{m}/{m}.v")]
    return files


def local(repo: str, rel: str) -> Path:
    return (SRAM_DEST if repo == "sram" else PDK_DEST) / rel


def raw_url(repo: str, rel: str) -> str:
    name, sha, _ = PDK_REPOS[repo]
    return f"https://raw.githubusercontent.com/{name}/{sha}/{rel}"


def main(check: bool = False) -> None:
    files = pdk_files()
    print(f"sky130：{len(files)} 个文件 → {PDK_DEST.relative_to(ROOT)}/ 和 {SRAM_DEST.relative_to(ROOT)}/")
    if check:
        for repo, rel in files:
            print(f"  {raw_url(repo, rel)}")
        return
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # 不走代理，直连 GitHub
    failed = 0
    for repo, rel in files:
        dest = local(repo, rel)
        if dest.exists() and dest.stat().st_size > 0:
            print(f"  已有  {rel}（{dest.stat().st_size:,} 字节）")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        try:
            req = urllib.request.Request(raw_url(repo, rel), headers={"User-Agent": "svlab-setup"})
            with opener.open(req, timeout=600) as resp, open(part, "wb") as out:
                shutil.copyfileobj(resp, out, 1 << 20)
                if resp.length:                       # 还有没收到的字节：连接断了，半截的文件不能要
                    raise OSError(f"中途断了，还差 {resp.length} 字节")
            part.replace(dest)
            print(f"  下载  {rel}（{dest.stat().st_size:,} 字节）")
        except OSError as e:
            failed += 1
            part.unlink(missing_ok=True)
            print(f"  失败  {rel}：{e}")
    lines = ["sky130_fd_sc_hd 标准单元库的一部分，由 python3 tools/setup.py --pdk 下载（只读数据，不要执行）。",
             f"写本文件的日期：{datetime.date.today().isoformat()}", ""]
    for key, (name, sha, date) in PDK_REPOS.items():
        used = {"google": "LICENSE 和 cells/", "efabless": "timing/*.lib", "sram": "../sky130_sram_macros/"}[key]
        branch = {"google": "main", "efabless": "master", "sram": "main"}[key]
        lines += [f"仓库 https://github.com/{name}",
                  f"  分支 {branch}，提交 {sha}（{date}），用于 {used}"]
    lines += ["", "文件（相对本目录）和字节数："]
    for repo, rel in files:
        p = local(repo, rel)
        rel = str(p.relative_to(PDK_DEST)) if repo != "sram" else "../sky130_sram_macros/" + rel
        lines.append(f"  {p.stat().st_size if p.exists() else '缺失':>10}  {rel}  [{repo}]")
    (PDK_DEST / "SOURCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if failed:
        sys.exit(f"{failed} 个文件下载失败；重跑本命令会只补缺的文件。")
    print(f"完成；来源和文件清单见 {(PDK_DEST / 'SOURCE.txt').relative_to(ROOT)}")


if __name__ == "__main__":
    main("--check" in sys.argv)
