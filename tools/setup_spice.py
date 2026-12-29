#!/usr/bin/env python3
"""下载 sky130 的晶体管模型和十几个标准单元的晶体管级网表，放进 .tools/pdk/sky130_spice/（约 15 MB）。

    python3 tools/setup_spice.py            下载（已有的文件跳过，断了重跑只补缺的）
    python3 tools/setup_spice.py --check    只列出要下载什么

分两批，全部钉在固定的提交上，都是 Apache-2.0。以前只装过第一批的，把同一条命令再运行一遍，会补上第二批：

第一批　标准单元用的，约 13 MB（“晶体管级仿真”“功耗”等几章）
  1. 晶体管模型：标准单元用的两种管子 nfet_01v8、pfet_01v8_hvt，五个工艺角各一份；另加 SRAM 位元专用的三种管子。
     来自 fossi-foundation 维护的 sky130_fd_pr。完整的模型库还有几十种器件，加起来上百 MB，这里用不到。
  2. 标准单元的提取网表：代工厂用版图提取工具（Calibre xRC）从版图里量出来的，带连线电阻、寄生电容和真实的扩散区尺寸。
     来自 google 的 sky130_fd_sc_hd 仓库的 new-spice 分支。主分支里也有 .spice，但那里只有管子，没有寄生。
  3. SRAM 的 6 管位元：sky130_fd_bd_sram。

第二批　模拟电路用的，约 2.2 MB（“数字芯片里的模拟零件”一章）
  4. 同一个 sky130_fd_pr 仓库、同一个提交里的 combined_models/continuous：厂家后来重新拟合的一套“连续”模型，每种器件一个文件，
     不再按尺寸分档。厚栅氧的 5 V 管子、双极晶体管、多晶硅电阻、MIM 电容、ESD 二极管都在里面。

下载完再生成几个小文件，仿真时只要包含其中一个：
  models_tt.spice、models_ss.spice …    第一批的模型，一个工艺角一个文件
  analog_tt.spice、analog_ss.spice …    第二批里书上用得到的器件。厂家自己的总入口 sky130.lib.spice 每次要读一秒多，它不到十分之一秒
  resistors_fixed.spice                 厂家的 models_resistors.spice，只改两处：补回 ngspice 读丢的温度系数，换掉 P 阱电阻的寄生二极管，见下面的 FIXES
已经装过的，把同一条命令再运行一遍就会重写这几个小文件，不用重新下载。
仿真器 ngspice 不在这里装：macOS 用 brew install ngspice，Ubuntu 用 sudo apt install ngspice。
"""
from __future__ import annotations

import datetime
import hashlib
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

# ── 第二批 ──
CONT = "combined_models/continuous"
CONT_TOP = ["sky130.lib", "models_global", "models_fet", "models_bjt", "models_diodes", "models_resistors", "models_capacitors",
            *(f"parameters_fet_{c}" for c in CORNERS), *(f"parameters_{k}_{x}" for k in ("res", "cap") for x in ("low", "nom", "high"))]
CONT_FETS = ["esd_nfet_05v0_nvt", "esd_nfet_g5v0d10v5", "esd_pfet_g5v0d10v5", "nfet_01v8", "nfet_01v8_esd", "nfet_01v8_lvt", "nfet_03v3_nvt", "nfet_05v0_nvt",
             "nfet_20v0", "nfet_20v0_iso", "nfet_20v0_nvt", "nfet_20v0_zvt", "nfet_g5v0d10v5", "nfet_g5v0d16v0", "nfet_g5v0d16v0_base",
             "pfet_01v8", "pfet_01v8_hvt", "pfet_01v8_lvt", "pfet_20v0", "pfet_g5v0d10v5", "pfet_g5v0d16v0", "pfet_g5v0d16v0_base"]
CONT_SHA256 = "7b6460de027a7e653c3211088303b0317353d69c7c80873863bd82866a2828fc"      # 这一批文件合在一起的校验和，算法见 fingerprint()
ANALOG_FETS = ["nfet_01v8", "pfet_01v8", "pfet_01v8_hvt", "nfet_g5v0d10v5", "pfet_g5v0d10v5", "nfet_05v0_nvt"]      # 书上的模拟电路用到的
ANALOG = {**{c: (c, "nom", 0) for c in CORNERS}, "hh": ("tt", "high", 0), "ll": ("tt", "low", 0), "mm": ("tt", "nom", 1)}      # 名字: (管子的工艺角, 电阻电容, 失配)

# ngspice 47 的毛病：电阻的阻值写成带 v() 的式子时，.model 里的 tc1、tc2 被悄悄丢掉。2000 欧那种多晶硅电阻正是这样写的，于是冷热都不变；
# 按模型文件它从 25 到 125 度要小 22%。这里把同一组系数写进式子（以 25 度为准），再从 .model 那一行拿掉，免得哪天 ngspice 改好了变成乘两次。
# 每一项：(找到的原文，换成什么)，原文必须正好出现一次
R2K = f"sw_{P}res_xhigh_po_rs"
FIXES = [
    ("/ (sub1+sub2*tanh(sub3*sub5)) }", f"/ (sub1+sub2*tanh(sub3*sub5)) * (1+(-1.47e-3-5e-7*{R2K})*(temper-25)+2.7e-6*(temper-25)*(temper-25)) }}"),
    (f".model resbody r tc1 = {{-1.47e-3-5e-7*{R2K}}} tc2 = 2.7e-6 tnom = 25", ".model resbody r"),
]
# 第二处：隔离 P 阱做的电阻 res_iso_pw。它的寄生二极管写着 rs = 900*1e-12，ngspice 拿它除以面积，串联电阻只有几十皮欧，也就是 4e10 西门子。
# 双精度的数加上 4e10 再减掉，留不住电阻自己的 2.6e-5 西门子，阻值于是一格一格地跳，26.5 微米长的一条在 25 度时多出 19%。
# 给它一只自己的二极管，串联电阻按每平方微米 900 欧算；别的器件用的那只不动
WELL = f"{P}model__parasitic__diode_pw2dn"
FIXES += [(f"xdnw{k} r{k - 1} b {WELL} area", f"xdnw{k} r{k - 1} b {WELL}_r900 area") for k in (1, 2)]


def digital_files() -> list[tuple[str, str]]:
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


def analog_files() -> list[tuple[str, str]]:
    return [("pr", f"{CONT}/{f}.spice") for f in CONT_TOP] + [("pr", f"{CONT}/models_fet/{P}{f}.spice") for f in CONT_FETS]


def files() -> list[tuple[str, str]]:
    return digital_files() + analog_files()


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


def fingerprint(todo: list[tuple[str, str]]) -> str:
    """一批文件合在一起的 sha256：按路径排好，依次放进每个文件的路径、长度和内容。"""
    h = hashlib.sha256()
    for repo, rel in sorted(todo):
        data = local(repo, rel).read_bytes()
        h.update(f"{rel} {len(data)}\n".encode() + data)
    return h.hexdigest()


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


def fixed_resistors() -> str:
    text = local("pr", f"{CONT}/models_resistors.spice").read_text(encoding="utf-8")
    for old, new in FIXES:
        if text.count(old) != 1:
            sys.exit(f"models_resistors.spice 里没有找到要改的那一句：{old}")
        text = text.replace(old, new)
    diodes = local("pr", f"{CONT}/models_diodes.spice").read_text(encoding="utf-8")
    diode = re.search(rf"(?ms)^\.subckt\s+{WELL}\s.*?^\.ends {WELL}\n", diodes)[0]
    if diode.count("rs = {900*1e-12}") != 1:
        sys.exit("models_diodes.spice 里没有找到要改的那一句：rs = {900*1e-12}")
    diode = diode.replace("rs = {900*1e-12}", "rs = 900").replace(WELL, WELL + "_r900")
    return ("* 厂家的 models_resistors.spice，由 tools/setup_spice.py 改了两处：res_xhigh_po 的温度系数写进式子里，因为 ngspice 会丢掉 .model 里的；\n"
            "* res_iso_pw 用自己的寄生二极管（在文件末尾），串联电阻是 900 欧·平方微米\n" + text + "\n" + diode)


def glue_analog(name: str) -> str:
    """模拟电路用的那一套，照厂家的 sky130.lib.spice 里同名的一节写，只留下书上用得到的几种管子。"""
    fet, rc, mm = ANALOG[name]
    inc = [f"parameters_fet_{fet}", f"parameters_res_{rc}", f"parameters_cap_{rc}", "models_global", *(f"models_fet/{P}{f}" for f in ANALOG_FETS),
           "models_bjt", "models_diodes", "models_capacitors"]
    what = {"hh": "典型的管子，电阻和电容都偏大", "ll": "典型的管子，电阻和电容都偏小", "mm": "典型的管子，再给每个器件加上随机的失配"}.get(name, f"管子的工艺角 {fet}")
    return "\n".join([
        f"* sky130 模拟器件的模型，{what}：由 tools/setup_spice.py 生成",
        "* 尺寸一律以微米为单位（w=0.65 就是 0.65 um）",
        f".param mc_mm_switch={mm}", ".param mc_pr_switch=0", ".param corner_factor=1", ".param process_mc_factor=1", ".param mismatch_factor=1",
        *[f'.include "models/{CONT}/{x}.spice"' for x in inc], '.include "resistors_fixed.spice"', ""])


def put(name: str, text: str) -> None:
    """内容没有变就不重写：别的终端里可能正有仿真在读它。"""
    f = DEST / name
    if not f.exists() or f.read_text(encoding="utf-8") != text:
        f.write_text(text, encoding="utf-8")


def main(check: bool = False) -> None:
    parts = [("标准单元用的模型和提取网表", digital_files()), ("模拟电路用的器件模型（5 V 管子、双极晶体管、电阻、电容、二极管）", analog_files())]
    print(f"sky130 晶体管模型和提取网表：{sum(len(t) for _, t in parts)} 个文件 → {DEST.relative_to(ROOT)}/")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))       # 不走代理，直连 GitHub
    bad = 0
    for title, todo in parts:
        have = [f for f in todo if local(*f).exists() and local(*f).stat().st_size > 0]
        if check:
            print(f"── {title}：{len(todo)} 个文件，已经有 {len(have)} 个")
            for repo, rel in todo:
                print(f"  {url(repo, rel)}")
            continue
        if len(have) == len(todo):
            print(f"── {title}：{len(todo)} 个文件都已经有了")
            continue
        print(f"── {title}：{len(todo)} 个文件，" + (f"已经有 {len(have)} 个，补上 {len(todo) - len(have)} 个" if have else "都要下载"))
        for repo, rel in todo:
            how = fetch(repo, rel, opener)
            if how != "已有":
                size = f"（{local(repo, rel).stat().st_size:,} 字节）" if local(repo, rel).exists() else ""
                print(f"  {how}  {rel}{size}", flush=True)
            bad += how.startswith("失败")
    if check:
        return
    if bad:
        sys.exit(f"{bad} 个文件下载失败；重跑本命令会只补缺的文件。")
    if fingerprint(analog_files()) != CONT_SHA256:
        for f in analog_files():
            local(*f).unlink()
        sys.exit("模拟电路用的器件模型和写书时的不一样（校验和不对），已经删掉。重新运行本命令再下载一次；还是不对，多半是网络中间有东西改了内容。")
    for c in CORNERS:
        put(f"models_{c}.spice", glue(c))
    put("resistors_fixed.spice", fixed_resistors())
    for c in ANALOG:
        put(f"analog_{c}.spice", glue_analog(c))
    todo = files()
    lines = ["sky130 的晶体管模型和提取网表的一部分，由 python3 tools/setup_spice.py 下载（只读数据，不要执行）。",
             "models_*.spice、analog_*.spice 和 resistors_fixed.spice 是下载之后生成的，其余与仓库里的文件逐字节相同。许可证都是 Apache-2.0，原文见各目录的 LICENSE。",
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
