"""装好“从 RTL 到版图”用的工具和工艺库，全部放在课程目录的 .tools/ 里，不改动系统。

    python3 tools/setup_gds.py                 装工具（Python 轮子，约 160 MB）和 sky130 工艺库（约 150 MB）
    python3 tools/setup_gds.py --check         只看要下载什么、多大，不下载
    python3 tools/setup_gds.py --sram          另外装 SRAM 硬宏（约 29 MB，“片上存储器”那个实验用）
    python3 tools/setup_gds.py --ihp           给整颗芯片那一章装 IHP 的 130 nm 工艺库（下载 527 MB，装好 290 MB；不装 sky130）
    python3 tools/setup_gds.py --spice         另外装把晶体管模型编译给 ngspice 用的程序（49 MB，仿真焊盘用）
    python3 tools/setup_gds.py --klayout       另外装 KLayout 程序：看版图的界面，加上第二套 DRC（macOS 下载约 100 MB）
    python3 tools/setup_gds.py --mirror tuna   轮子从清华镜像下载（tuna / aliyun / pypi；国内默认就会先试镜像）
    python3 tools/setup_gds.py --image         改用容器：下载 LibreLane 的镜像文件（1.6 GB），见下面的说明

默认的装法不需要容器。流程本身是 LibreLane 3.1.0（OpenLane 2 的继任者），从这一版起，它要用的工具都有现成的轮子：
    OpenROAD（布图规划、布局、时钟树、布线、寄生提取、静态时序）、OpenSTA、Yosys、Magic（DRC、抽取）、Netgen（LVS）、KLayout 的 Python 模块
有轮子的平台：macOS 15 以上的 Apple 芯片；Linux x86-64 和 arm64（glibc 2.28 以上，Windows 用 WSL2）。Intel 的 Mac 没有，要用容器。
唯一没有轮子的是“用 KLayout 跑的第二套 DRC”：它的规则文件是 Ruby 写的，要完整的 KLayout 程序，用 --klayout 装。Magic 的那套 DRC 不受影响。
Verilator 用课程里 OSS CAD Suite 自带的。

轮子的版本和 sha256 钉在 asic/gds/requirements.txt，工艺库的 sha256 钉在下面：从哪里下载都行，内容不对就不装。
下载中断了，重新运行同一条命令会接着下。
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import LOCAL, ROOT  # noqa: E402
from gds_fetch import fetch_file, fetch_image  # noqa: E402

LIBRELANE = "3.1.0"
HOME = LOCAL / "librelane"                           # 这条流程的东西都在这里
VENV = HOME / "venv"
REQ = ROOT / "asic" / "gds" / "requirements.txt"
DL = HOME / "dl"
# Ubuntu 22.04 的 Python 是 3.10，太旧；更新的 Ubuntu 和 Debian 默认又不带建虚拟环境要的 ensurepip。都不必请管理员装包：
# 下载一份独立编译好的 Python（python-build-standalone，官网公布的 sha256），放在 .tools/ 里，只给版图工具用
OWN = "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16+20261215-{}-unknown-linux-gnu-install_only_stripped.tar.gz"
OWN_SHA = {"x86_64": "482ab7e324d42b0701f9ae88a8a86e9591b84a9a89d69e91d760796474609aad", "aarch64": "377068f63325422b75679c9c1b3f9a73d5630ea545b289cfe4bc6b969dfd1c20"}

# ── 工艺库：open_pdks 的一个固定版本，由 FOSSi 基金会的 ciel 项目编好发布。LibreLane 3.1.0 自己钉的也是这一版 ──
PDK = "sky130A"
PDK_HASH = "18519922fbe66f4bb44388c662ab9bb1daa19f53"
PDK_URL = f"https://github.com/fossi-foundation/ciel-releases/releases/download/sky130-{PDK_HASH}"
PDK_ROOT = HOME / "pdk" / "ciel" / "sky130" / "versions" / PDK_HASH      # 和 ciel 自己的目录结构一样
PDK_FILES = {   # 名字: (sha256, 压缩后的 MB, 里面是什么)
    "common": ("f2ee3acc6164c1d3957d65bae348e58549310d69be14cd893590ff9ad3ef3afc", 6.5, "工艺文件：Magic、KLayout、Netgen、LibreLane 的配置"),
    "sky130_fd_pr": ("393ce36f97e82b0be365a51135fd4882f6752dfaca632726e79a2b28a3158fbb", 13.9, "晶体管等器件的模型"),
    "sky130_fd_sc_hd": ("fb8761e8cba5bcebde61cf24cac37af0f1c1d169a71ef09f40a678e247708168", 127.1, "高密度标准单元库：LEF、Liberty、GDS、SPICE、Verilog"),
}
SRAM_FILES = {
    "sky130_sram_macros": ("60ae1696ba70ec8b723108d3c6bebddd15932aba217445ec38c8ff58bef4f0a0", 28.7, "OpenRAM 生成的 SRAM 硬宏"),
}

# ── IHP 的 130 nm 工艺库 SG13G2（只有 --ihp 才装）：带 IO 单元、SRAM 宏和整颗芯片的规则文件。版本也是 LibreLane 3.1.0 自己钉的 ──
IHP = "ihp-sg13g2"
IHP_HASH = "e73adb4045731ddec21634146d536380057f6a26"
IHP_URL = f"https://github.com/fossi-foundation/ciel-releases/releases/download/ihp-sg13-{IHP_HASH}"
IHP_ROOT = HOME / "pdk" / "ciel" / "ihp-sg13" / "versions" / IHP_HASH
IHP_FILES = {
    "common": ("9177061a82d202320b2f6b8859473a713beabfd720512fc04940820874db0808", 505.0, "工艺文件：Magic、KLayout、Netgen、ngspice、LibreLane 的配置"),
    "sg13g2_stdcell": ("0f5716896269e6246c38b74bfe6232fa728086a666debbfa6d1326ff77fb4612", 6.4, "标准单元库"),
    "sg13g2_io": ("2f5d5f9d4886b6cee286ed0f5fbdefc8edce3cc10a5819021eb9d47d7090afb7", 12.9, "IO 单元：焊盘环用的 80 × 180 µm 的那些"),
    "sg13g2_sram": ("fb93b2f252bad384be2967cbde0c5068a779eaa900880906781a9d4b3a34f5e7", 2.6, "SRAM 硬宏：单口 20 种、双口 10 种"),
    "sg13g2_pr": ("f6f9301d587db0c91f4c6c8b696eed897bd4035c5b3dcd1a53ff214314e5a418", 0.2, "晶体管等器件"),
}
# common 里大半是芯片的实测数据（450 MB）和电磁场仿真的例子，做版图用不上，不解开
IHP_SKIP = ("libs.doc/meas", "libs.tech/palace", "libs.tech/openems", "libs.tech/gnucap")

# ── openvaf-r：把 Verilog-A 写的晶体管模型编译成 ngspice 能装进去的 .osdi（只有 --spice 才装）。它自己只发布 Linux 和 Windows 的程序，
#    macOS 上借用 Python 包 vacask 里带的那一个 ──
VAF_FILES = {
    ("Darwin", "arm64"): ("bd/0f/26c15532aa015a4ebfc8f4a819f07be2b5c5749023323b3e378cfc2b9128/vacask-0.3.4.dev7-cp311-cp311-macosx_15_0_arm64.whl",
                          "d3d3e5e30215a8518227472827d997a40df23577b16fc81da8ae3d596f3f7077"),
}

# ── 备用路线：LibreLane 的容器镜像，什么都齐（包括 KLayout 的 DRC）──
IMAGE = f"ghcr.io/librelane/librelane:{LIBRELANE}"
IMAGE_DIGEST = "sha256:7ef59cbef9f3285e519f94ae394147614e0cdf10c65f0b9635d98be2860e0830"

# ── KLayout 程序（只有 --klayout 才下载）──
KLAYOUT_VER = "0.30.14"
KLAYOUT_URL = "https://www.klayout.org/downloads/"
KLAYOUT_DMG = {27: "arm64ST-klayout-0.30.14-macOS-GoldenGate-C32-1-qt5MP-RsysPsys.dmg", 26: "arm64ST-klayout-0.30.14-macOS-Tahoe-C32-1-qt5MP-RsysPsys.dmg"}
KLAYOUT_MD5 = {27: "1f757d0744b3c0471cbe729fab528c7d", 26: "283e0e93ed45a76e2e5086a47ad8ed04"}      # 官网只公布 MD5

MIRRORS = {"tuna": "https://pypi.tuna.tsinghua.edu.cn/simple", "aliyun": "https://mirrors.aliyun.com/pypi/simple", "pypi": "https://pypi.org/simple"}


def clean_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k.lower() not in ("http_proxy", "https_proxy", "all_proxy")}
    return env | {"NO_PROXY": "*", "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PYTHONDONTWRITEBYTECODE": "1", "PIP_CONFIG_FILE": os.devnull}


def run(cmd: list, quiet: bool = False) -> int:
    print("$ " + " ".join(str(c).replace(str(ROOT) + "/", "") for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd], env=clean_env(), stdout=subprocess.PIPE if quiet else None, stderr=subprocess.STDOUT if quiet else None)
    if quiet and r.returncode:
        print((r.stdout or b"").decode("utf-8", "replace")[-3000:])
    return r.returncode


# ───────────────────────────────── 工具 ─────────────────────────────────
def pick_python() -> str:
    """找一个能建虚拟环境的 Python 3.11 – 3.14：依赖里最挑的那个包从 3.11 起，pyosys 的轮子到 3.14 为止。"""
    cands = []
    if platform.system() == "Darwin":                # Linux 上那一份要靠一个加载器启动，不能用来建虚拟环境
        cands.append(LOCAL / "oss-cad-suite" / "py3bin" / "python3")
    cands += [sys.executable] + [shutil.which(f"python3.{k}") for k in (13, 12, 14, 11)]
    for c in cands:
        if not c or not Path(c).exists():
            continue
        r = subprocess.run([str(c), "-c", "import sys, ensurepip, venv; print(sys.version_info[1] if sys.version_info[0] == 3 else 0)"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip().isdigit() and 11 <= int(r.stdout) <= 14:
            return str(c)
    if platform.system() == "Linux":
        return own_python()
    sys.exit("没有找到 Python 3.11 – 3.14。先运行 python3 tools/setup.py 装好 OSS CAD Suite（自带 Python 3.11）。")


def own_python() -> str:
    exe, m = HOME / "python" / "bin" / "python3", platform.machine()
    if exe.exists():
        return str(exe)
    print("系统里没有合用的 Python（要 3.11 – 3.14，并且带 ensurepip），另外下载一份，只放在 .tools/ 里")
    arc = DL / f"python-{m}.tar.gz"
    DL.mkdir(parents=True, exist_ok=True)
    fetch_file(OWN.format(m).replace("+", "%2B"), arc, OWN_SHA[m])
    tmp = HOME / "python.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    if run(["tar", "-xzf", arc, "-C", tmp]):          # 压缩包里只有一个目录 python/
        sys.exit("解不开下载来的 Python")
    (tmp / "python").rename(HOME / "python")
    shutil.rmtree(tmp)
    arc.unlink()
    return str(exe)


def platform_ok() -> str:
    s, m = platform.system(), platform.machine()
    if s == "Darwin" and m == "arm64":
        if int(platform.mac_ver()[0].split(".")[0]) >= 15:
            return ""
        return "OpenROAD 的轮子要 macOS 15 以上。"
    if s == "Linux" and m in ("x86_64", "aarch64"):
        return ""
    return f"{s} {m} 没有现成的轮子。"


def index_url(want: str) -> str:
    if want:
        return MIRRORS[want]
    best, best_t = "pypi", 1e9                       # 没指定就各试一次，用最快的
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for name, base in MIRRORS.items():
        t0 = time.time()
        try:
            op.open(urllib.request.Request(base + "/pyosys/", headers={"User-Agent": "svlab-setup"}), timeout=8).read()
        except OSError:
            continue
        if (t := time.time() - t0) < best_t:
            best, best_t = name, t
    print(f"轮子从 {best} 下载（试了 {len(MIRRORS)} 处，它最快，{best_t:.1f} s）")
    return MIRRORS[best]


def setup_tools(mirror: str) -> None:
    py = VENV / "bin" / "python"
    if py.exists() and subprocess.run([str(py), "-c", f"import librelane, odb, pyosys, klayout.db; assert librelane.__version__ == '{LIBRELANE}'"],
                                      capture_output=True).returncode == 0:
        print(f"工具已经装好：{VENV.relative_to(ROOT)}（LibreLane {LIBRELANE}）")
        return
    why = platform_ok()
    if why:
        sys.exit(why + "请改用容器：python3 tools/setup_gds.py --image")
    base = pick_python()
    print(f"虚拟环境用 {base}")
    if VENV.exists():
        shutil.rmtree(VENV)
    if run([base, "-m", "venv", "--without-pip", VENV]) or run([py, "-m", "ensurepip", "--default-pip"], quiet=True):
        sys.exit("建虚拟环境失败")
    url = index_url(mirror)
    for attempt in range(4):                         # 网络不稳时 pip 会半途而废；装过的不会重下
        if run([py, "-m", "pip", "install", "--no-compile", "--only-binary", ":all:", "--require-hashes", "--retries", "10", "--timeout", "60",
                "-i", url, "-r", REQ]) == 0:
            break
        print(f"第 {attempt + 1} 次没有装完，重试")
    else:
        sys.exit("装不上。换一个镜像再试：--mirror aliyun 或 --mirror pypi")
    print("工具装好了。")


# ───────────────────────────────── 工艺库 ─────────────────────────────────
# 解压用虚拟环境里的 Python（系统的 Python 不一定认识 zstd）。每个压缩包里有两种工艺，只取要的那一种：sky130A 不要 sky130B，sg13g2 不要 sg13cmos5l
UNPACK = """
import sys, tarfile, pathlib, zstandard
src, dest, keep, skip = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3], tuple(f"{sys.argv[3]}/{x}/" for x in sys.argv[4:])
n = size = 0
with zstandard.open(src, "rb") as f, tarfile.open(fileobj=f, mode="r|") as t:
    for m in t:
        if m.isdir() or not m.name.startswith(keep + "/") or m.name.startswith(skip) or ".." in m.name:
            continue
        if not m.isfile():                 # 这一版的包里只有普通文件；万一有别的，宁可停下来也不要悄悄漏掉
            sys.exit(f"{src}：{m.name} 不是普通文件")
        p = dest / m.name
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "wb") as g:
            r = t.extractfile(m)
            while b := r.read(1 << 20):
                g.write(b)
        n += 1
        size += m.size
print(f"  解开  {pathlib.Path(src).name}：{n} 个文件，{size / 1e6:.0f} MB")
"""

# 工艺库的配置文件里写死了焊盘库 sky130_fd_io 的路径，没有装它，LibreLane 连别的设计也不肯跑。
# 焊盘库（另外 116 MB）只有给整颗芯片做一圈焊盘时才用得上，所以在配置文件末尾加一段：目录不在，就当没有这些变量。
PAD_MARK = "# ── tools/setup_gds.py 加的 ──"
PAD_PATCH = f"""
{PAD_MARK}
# 没有安装焊盘库时，去掉指向它的变量
if {{ ![file isdirectory "$::env(PDK_ROOT)/$::env(PDK)/libs.ref/sky130_fd_io"] }} {{
    foreach v {{PAD_CELL_LIBRARY PAD_LEFS PAD_GDS PAD_VERILOG_MODELS PAD_CDLS}} {{
        if {{ [info exists ::env($v)] }} {{ unset ::env($v) }}
    }}
}}
"""


def patch_pdk() -> None:
    cfg = PDK_ROOT / PDK / "libs.tech" / "librelane" / "config.tcl"
    t = cfg.read_text(encoding="utf-8")
    if PAD_MARK not in t:
        cfg.write_text(t.rstrip("\n") + "\n" + PAD_PATCH, encoding="utf-8")
        print("工艺库的配置：没有焊盘库也能用")


def setup_pdk(files: dict, pdk: str = PDK, root: Path = PDK_ROOT, base: str = PDK_URL, skip: tuple = ()) -> None:
    done = root / pdk / ".installed"
    have = set(done.read_text().split()) if done.exists() else set()
    for name, (sha, mb, what) in files.items():
        if name in have:
            print(f"工艺库已有  {name}（{what}）")
            continue
        arc = DL / f"{name}.tar.zst"
        fetch_file(f"{base}/{name}.tar.zst", arc, sha)
        if subprocess.run([str(VENV / "bin" / "python"), "-I", "-B", "-c", UNPACK, str(arc), str(root), pdk, *skip]).returncode:
            sys.exit(f"解开 {name} 失败")
        have.add(name)
        done.write_text("\n".join(sorted(have)) + "\n")
        arc.unlink()
    if pdk != PDK:
        return
    src = PDK_ROOT / PDK / "SOURCES"
    if not src.exists():
        src.write_text(f"open_pdks {PDK_HASH}\n")
    patch_pdk()


# ───────────────────────────────── 晶体管模型的编译器 ─────────────────────────────────
def setup_openvaf(mirror: str) -> None:
    home = HOME / "openvaf"
    exe = home / "vacask" / "bin" / "openvaf-r"
    if exe.exists():
        print(f"openvaf-r 已经装好：{exe.relative_to(ROOT)}")
        return
    k = (platform.system(), platform.machine())
    if k not in VAF_FILES:
        print("这个平台请到 https://github.com/OpenVAF-Reloaded/OpenVAF/releases 下载 openvaf-r，放进 " + str(exe.parent.relative_to(ROOT)) + "/")
        return
    import zipfile
    path, sha = VAF_FILES[k]
    base = {"tuna": "https://pypi.tuna.tsinghua.edu.cn/packages/", "aliyun": "https://mirrors.aliyun.com/pypi/packages/"}.get(mirror, "https://files.pythonhosted.org/packages/")
    whl = DL / path.rsplit("/", 1)[1]
    fetch_file(base + path, whl, sha)
    with zipfile.ZipFile(whl) as z:                  # 只取编译器、它要的动态库和许可证
        for i in z.infolist():
            if not i.is_dir() and ".." not in i.filename and ("/bin/" in i.filename or "/.dylibs/" in i.filename or "/licenses/" in i.filename):
                p = home / i.filename
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(z.read(i))
    exe.chmod(0o755)
    whl.unlink()
    print("openvaf-r 装好了（GPL-3.0；来自 PyPI 的 vacask 0.3.4.dev7）")


# ───────────────────────────────── KLayout 程序 ─────────────────────────────────
def setup_klayout() -> None:
    app = HOME / "klayout.app"
    if app.exists():
        print(f"KLayout 已经装好：{app.relative_to(ROOT)}")
        return
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        print("Linux（x86-64）请到 https://www.klayout.de/build.html 下载对应发行版的安装包，例如 Ubuntu 24：")
        print(f"    {KLAYOUT_URL}Ubuntu-24/klayout_{KLAYOUT_VER}-1_amd64.deb     然后 sudo apt install ./klayout_{KLAYOUT_VER}-1_amd64.deb")
        print("流程会自动用 PATH 里的 klayout。arm64 的 Linux 没有现成的包，跳过这一步，或者用容器。")
        return
    ver = int(platform.mac_ver()[0].split(".")[0])
    if ver not in KLAYOUT_DMG:
        sys.exit(f"KLayout {KLAYOUT_VER} 没有给 macOS {ver} 的 Apple 芯片版，请到 https://www.klayout.de/build.html 看看别的版本。")
    dmg = DL / KLAYOUT_DMG[ver]
    fetch_file(KLAYOUT_URL + "MacOS/ARM64/" + dmg.name, dmg)
    import hashlib
    md5 = hashlib.md5(dmg.read_bytes()).hexdigest()
    if md5 != KLAYOUT_MD5[ver]:
        dmg.unlink()
        sys.exit(f"KLayout 安装包的 MD5 不对（{md5}），已删除，请重跑")
    print(f"KLayout {KLAYOUT_VER} 的安装包已经下载、核对过：{dmg.relative_to(ROOT)}")
    print("剩下的一步要你自己动手：在访达里双击它，把里面的 klayout.app 拖进 " + str(app.parent.relative_to(ROOT)) + "/ 文件夹。")
    print("之后流程会自动用它跑第二套 DRC；看版图：open " + str(app.relative_to(ROOT)) + " --args 文件.gds")


def main(argv: list[str]) -> int:
    def opt(name: str) -> str:
        return argv[argv.index(name) + 1] if name in argv else ""
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    ihp = "--ihp" in argv
    files = IHP_FILES if ihp else dict(PDK_FILES) | (SRAM_FILES if "--sram" in argv else {})
    if "--check" in argv:
        print(f"平台：{platform.system()} {platform.machine()}；{platform_ok() or '有现成的轮子，不需要容器'}")
        print(f"工具：LibreLane {LIBRELANE} 和 {sum(1 for t in REQ.read_text().splitlines() if '==' in t) - 1} 个依赖，约 160 MB → {VENV.relative_to(ROOT)}（装好约 420 MB）")
        for name, (_, mb, what) in files.items():
            print(f"工艺库：{mb:6.1f} MB  {name}（{what}）")
        print(f"  → {(IHP_ROOT if ihp else PDK_ROOT).relative_to(ROOT)}")
        return 0
    HOME.mkdir(parents=True, exist_ok=True)
    if "--image" in argv:
        arch = {"arm64": "arm64", "aarch64": "arm64"}.get(platform.machine(), "amd64")
        out = DL / f"librelane-{LIBRELANE}-{arch}.tar"
        fetch_image(IMAGE, out, arch, IMAGE_DIGEST)
        print(f"镜像文件：{out.relative_to(ROOT)}。装进容器工具（三选一）：")
        print(f"    docker load -i {out.relative_to(ROOT)}\n    podman load -i {out.relative_to(ROOT)}\n    container image load -i {out.relative_to(ROOT)}")
        print("工艺库仍然要装；容器里的 LibreLane 用同一份。")
    else:
        setup_tools(opt("--mirror"))
    if ihp:
        setup_pdk(files, IHP, IHP_ROOT, IHP_URL, IHP_SKIP)
    else:
        setup_pdk(files)
    if "--spice" in argv:
        setup_openvaf(opt("--mirror"))
    if "--klayout" in argv:
        setup_klayout()
    print("\n完成。接着试第一颗芯片：make -C asic/chip hello" if ihp else "\n完成。接着试第一个设计：make -C asic/gds gds D=counter")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
