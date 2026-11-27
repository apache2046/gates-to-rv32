"""把课程用到的开源 EDA 工具装进本目录的 .tools/（不改动系统）。

    python3 tools/setup.py                下载并解压 OSS CAD Suite，再装 netlistsvg
    python3 tools/setup.py --check        只看将要下载什么，不下载
    python3 tools/setup.py --pdk          只下载 SkyWater sky130 标准单元库的一小部分（流片那一章用）
    python3 tools/setup.py --pdk --check  只列出要下载的 PDK 文件，不下载
    python3 tools/setup.py --ics55        另外下载 55 nm 的 ICsprout55 开源 PDK 的一部分（约 190 MB，解开约 360 MB）

OSS CAD Suite 是 YosysHQ 每日构建的工具合集（Yosys、SymbiYosys、nextpnr、Icarus Verilog、
Verilator、GTKWave 和几个 SMT 求解器），一个压缩包，解压即用。
支持 Linux x64 / arm64 与 macOS x64 / arm64；Windows 请在 WSL 里运行。

--pdk 下载到 .tools/pdk/sky130_fd_sc_hd/：三个工艺角的 Liberty（.lib，各约 12 MB）和十几个单元的
LEF / SPICE / Verilog 模型，共约 39 MB。文件清单写死在下面，并钉在固定的提交上，每个读者拿到的都一样。
单元视图来自 google/skywater-pdk-libs-sky130_fd_sc_hd；这个仓库只有拆成每单元 JSON 的时序数据，
没有拼好的 .lib，所以 .lib 取自 efabless 的同名分叉（open_pdks 用的就是它）。两者都是 Apache-2.0。
另外从 efabless/sky130_sram_macros（OpenRAM 生成的 SRAM 硬宏，Apache-2.0）取两个宏的外形、配置和时序模型，
放在 .tools/pdk/sky130_sram_macros/，第 18 章拿它们和触发器搭的存储器比面积。
"""
from __future__ import annotations

import datetime
import json
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools"
API = "https://api.github.com/repos/YosysHQ/oss-cad-suite-build/releases/latest"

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


def setup_pdk(check: bool) -> None:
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
    print("接着可以运行：python3 tools/libview.py census")


# ── ICsprout55（ICS55）：浙江创芯的 55 nm 开源 PDK，第 18 章拿它和 sky130 比 ──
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


def setup_ics55(check: bool) -> None:
    import hashlib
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
    # 源码包：只取需要的文件；成员名去掉第一级目录，按仓库里的相对路径存放
    with tarfile.open(arc_dir / ICS55_ASSETS[0][1]) as tar:
        for m in tar.getmembers():
            rel = m.name.split("/", 1)[1] if "/" in m.name else ""
            if m.isfile() and rel.startswith(ICS55_SRC_KEEP):
                m.name = rel
                tar.extract(m, ICS55_DEST, filter="data")
    # 时序库：只取三个工艺角
    want = {f"liberty/{p.name}" for p in libs}
    with tarfile.open(arc_dir / ICS55_ASSETS[1][1], "r:bz2") as tar:
        for m in tar:
            if m.isfile() and m.name in want:
                print(f"  解出  {m.name}（{m.size / 2**20:.0f} MB）")
                tar.extract(m, ICS55_DEST, filter="data")
    shutil.rmtree(arc_dir)
    lines = ["ICsprout55（ICS55）开源 PDK 的一部分，由 python3 tools/setup.py --ics55 下载（只读数据，不要执行）。",
             f"写本文件的日期：{datetime.date.today().isoformat()}", f"仓库 https://github.com/{ICS55_REPO}（Apache-2.0）"]
    lines += [f"  发布 {tag}：{name}，sha256 {sha}" for tag, name, sha in ICS55_ASSETS]
    lines += ["", "注意：ICS55 目前是预览版，仓库明确禁止用于任何商业量产流片。", "", "文件和字节数："]
    lines += [f"  {p.stat().st_size:>11}  {p.relative_to(ICS55_DEST)}" for p in sorted(ICS55_DEST.rglob("*")) if p.is_file()]
    (ICS55_DEST / "SOURCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"完成；来源和文件清单见 {(ICS55_DEST / 'SOURCE.txt').relative_to(ROOT)}")


def platform_tag() -> str:
    system = {"Darwin": "darwin", "Linux": "linux"}.get(platform.system())
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x64", "AMD64": "x64"}.get(platform.machine())
    if not system or not arch:
        sys.exit(f"暂不支持的平台：{platform.system()} {platform.machine()}（Windows 请使用 WSL）")
    return f"{system}-{arch}"


def latest_asset(tag: str) -> tuple[str, str, int]:
    req = urllib.request.Request(API, headers={"User-Agent": "svlab-setup", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        release = json.load(resp)
    for asset in release["assets"]:
        if f"-{tag}-" in asset["name"] and asset["name"].endswith(".tgz"):
            return asset["name"], asset["browser_download_url"], asset["size"]
    sys.exit(f"最新发布（{release['tag_name']}）里没有 {tag} 的压缩包")


def download(url: str, dest: Path, size: int) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size == size:
        print(f"已下载：{dest.name}")
        return
    print(f"下载 {dest.name}（{size / 2**20:.0f} MB）…")
    with urllib.request.urlopen(url, timeout=120) as resp, open(dest, "wb") as out:
        done = 0
        while chunk := resp.read(1 << 20):
            out.write(chunk)
            done += len(chunk)
            print(f"\r  {done / 2**20:6.0f} / {size / 2**20:.0f} MB", end="", flush=True)
    print()


def main() -> None:
    if "--pdk" in sys.argv or "--ics55" in sys.argv:
        if "--pdk" in sys.argv:
            setup_pdk("--check" in sys.argv)
        if "--ics55" in sys.argv:
            setup_ics55("--check" in sys.argv)
        return
    tag = platform_tag()
    name, url, size = latest_asset(tag)
    print(f"平台 {tag}，最新版本 {name}")
    if "--check" in sys.argv:
        print(url)
        return
    suite = DEST / "oss-cad-suite"
    if suite.exists():
        print(f"{suite.relative_to(ROOT)} 已存在；如需升级请先删除它。")
    else:
        archive = DEST / "dl" / name
        download(url, archive, size)
        print("解压…")
        with tarfile.open(archive) as tar:
            try:
                tar.extractall(DEST, filter="tar")     # Python ≥ 3.12：拒绝写到目标目录之外的成员
            except TypeError:
                tar.extractall(DEST)
    if shutil.which("npm"):
        print("安装 netlistsvg（画原理图）…")
        subprocess.run(["npm", "install", "--no-fund", "--no-audit", "--prefix", str(DEST / "node"), "netlistsvg"], check=False)
    else:
        print("没有找到 npm：netlistsvg 未安装，“make sch-…” 暂不可用（装好 Node.js 后重跑本脚本）。")
    print("\n完成。接着运行：make doctor")


if __name__ == "__main__":
    main()
