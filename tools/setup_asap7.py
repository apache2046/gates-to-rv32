"""下载 ASAP7 的标准单元时序库，合成一份课程的工具读得懂的 .lib，放进 .tools/pdk/asap7/（下载约 10 MB，合成以后 20 MB）。

    python3 tools/setup.py --asap7           下载、核对、合成；已经装好就什么也不做
    python3 tools/setup_asap7.py --check     只列出要下载什么

ASAP7 是亚利桑那州立大学和 ARM 编出来的“7 纳米”预测工艺，给教学和研究用：规则和晶体管模型齐全，
可是没有一家工厂照它生产，用它做的设计永远变不成芯片。“更小的晶体管”一章拿它和真实的 130 nm、55 nm 比。

来源：OpenROAD-flow-scripts 仓库里 ASAP7 平台的 NLDM 时序库，钉在固定的提交上，逐个核对 sha256。许可证是 BSD-3-Clause。
只取一种阈值（RVT）、一个工艺角（典型，0.70 V，25 °C）。原来分成五个文件，单位是皮秒和飞法；
课程的工具只读一个文件，单位是纳秒和皮法，所以合成的时候要换算。功耗、分状态的漏电、最小脉宽没有人读，删掉，文件小一半多。
"""
from __future__ import annotations

import datetime
import gzip
import hashlib
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".tools" / "pdk" / "asap7"
OUT = DEST / "asap7sc7p5t_rvt_tt.lib"
FLOW = ("The-OpenROAD-Project/OpenROAD-flow-scripts", "ab3f839e9229a2276ae3d50084233c7431d7bd2b", "flow/platforms/asap7/lib/NLDM")
CELL = ("The-OpenROAD-Project/asap7sc7p5t_28", "97f13d43256d3c43e76688d90e6d4f708669351c")
FILES = [       # 文件名, 字节数, sha256。第一个文件的开头用作合成以后的开头
    ("asap7sc7p5t_INVBUF_RVT_TT_nldm_220122.lib.gz", 69356, "8d6db2c2f83c3c162be54a5e102b2d379fcaaaef2db5f0b1d4152c395d01fea1"),
    ("asap7sc7p5t_SIMPLE_RVT_TT_nldm_211120.lib.gz", 446864, "073ac4b6b08f272b6953b0ad54d1d9743767a7d15a0e2964ed86cf44c3dbe00e"),
    ("asap7sc7p5t_AO_RVT_TT_nldm_211120.lib.gz", 4181747, "fe9f1c18e88ab129d63ad82adc256f3a85c7e38e47dabbe0a96749b41087dea1"),
    ("asap7sc7p5t_OA_RVT_TT_nldm_211120.lib.gz", 3765433, "bbe6d904d58c7367de1ed7639e4eae386c65fa0a5af26ae62dc5e4e2ec52b08b"),
    ("asap7sc7p5t_SEQ_RVT_TT_nldm_220123.lib", 1512690, "57a0b403485b99ebd676942af4673ac086b86c7c75fbdc3e5c0038501dd22ba3"),
]
LICENSE = ("LICENSE", 1531, "6f6244fdd72b8650af453f5962d01dce947e6fcd74a391a40e2ef863069a9a59")

NUMBER = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
DROP = re.compile(r"^\s*(internal_power|leakage_power|normalized_driver_waveform|minimum_period|statetable)\s*\(")
SCALAR = re.compile(r"^(\s*(?:(?:rise_|fall_|max_|min_)?capacitance|max_transition|default_max_transition|default_output_pin_cap)\s*:\s*)([-+\d.eE]+)\s*;")
VECTOR = re.compile(r"^\s*(index_[12]|values|(?:rise|fall)_capacitance_range)\s*\(")


def url(name: str) -> str:
    repo, sha, *folder = CELL if name == LICENSE[0] else FLOW
    return "/".join(["https://raw.githubusercontent.com", repo, sha, *folder, name])


# ───────────────────────── 合成 ─────────────────────────
def milli(text: str) -> str:
    """一段文字里的每个数都除以 1000：ps → ns，fF → pF。"""
    return NUMBER.sub(lambda m: f"{float(m[0]) * 1e-3:.6g}", text)


def convert(text: str) -> str:
    """一段 Liberty：删掉没人读的组，换算表格和电容的单位。按行处理，靠大括号数知道一组在哪里结束。"""
    out: list[str] = []
    depth, skip, table = 0, None, False                # skip：正在删的那一组外面有几层括号；table：正在一张表的中间
    for line in text.splitlines():
        step = line.count("{") - line.count("}")
        if skip is None and DROP.match(line):
            skip = depth
        depth += step
        if skip is not None:
            if depth <= skip and "}" in line:
                skip = None
            continue
        m = SCALAR.match(line)
        if m:
            line = f"{m[1]}{float(m[2]) * 1e-3:.6g};"
        elif table:
            line = milli(line)
            table = ");" not in line
        elif VECTOR.match(line):
            k = line.index("(")                          # index_1、values 这些名字里的数字不能动
            line = line[:k] + milli(line[k:])
            table = ");" not in line
        out.append(line)
    return "\n".join(out)


def split(text: str) -> tuple[str, str]:
    """(开头, 全部单元)。最后那个右括号属于 library，不要。"""
    k = re.search(r"^\s*cell\s*\(", text, re.M).start()
    return text[:k], text[k:text.rstrip().rfind("}")]


def templates(head: str) -> dict[str, str]:
    """开头里登记的表格形状：{名字: 原文}。几个文件用到的不完全一样，要合在一起。"""
    return {m[1]: m[0] for m in re.finditer(r"^\s*lu_table_template\s*\((\w+)\)\s*\{[^}]*\}", head, re.M)}


def join(texts: list[str]) -> str:
    head, seen, bodies = "", {}, []
    for text in texts:
        h, body = split(text)
        shapes = templates(h)
        if not head:
            head, seen = convert(h), shapes
            head = re.sub(r"library \(\w+\)", "library (asap7sc7p5t_rvt_tt)", head)
            head = head.replace('time_unit : "1ps"', 'time_unit : "1ns"').replace("capacitive_load_unit (1,ff)", "capacitive_load_unit (1,pf)")
        for name, source in shapes.items():
            if name not in seen:
                head += "\n" + convert(source)
                seen[name] = source
        bodies.append(convert(body))
    return head + "\n" + "\n".join(bodies) + "\n}\n"


def verify(text: str) -> str:
    """合成得对不对，抽几个已知的数看一看。返回错在哪里；没有错就是空的。"""
    cells = re.findall(r"^\s*cell\s*\((\w+)\)", text, re.M)
    inv = text[text.index("cell (INVx1_ASAP7_75t_R)"):]
    area = float(re.search(r"area\s*:\s*([\d.]+)", inv)[1])
    cap = float(re.search(r"^\s*capacitance\s*:\s*([\d.eE+-]+)", inv, re.M)[1])
    if len(cells) != len(set(cells)) or len(cells) < 180:
        return f"单元个数不对：{len(cells)}"
    if text.count("{") != text.count("}"):
        return "大括号没有配对"
    if '"1ns"' not in text or "(1,pf)" not in text:
        return "单位没有换过来"
    if abs(area - 0.04374) > 1e-6 or not 0.0004 < cap < 0.0008:
        return f"INVx1 的面积 {area} µm²、输入电容 {cap} pF 不对"
    return ""


# ───────────────────────── 下载 ─────────────────────────
def fetch(name: str, size: int, sha: str, opener) -> bytes:
    req = urllib.request.Request(url(name), headers={"User-Agent": "svlab-setup"})
    with opener.open(req, timeout=300) as resp:
        data = resp.read()
    if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
        sys.exit(f"{name} 和登记的不一样（{len(data):,} 字节，应当是 {size:,}）。网络可能中途断了，重新运行一次；还是这样，就不要用它。")
    print(f"  下载并核对  {name}（{size:,} 字节）", flush=True)
    return data


def main(check: bool = False) -> None:
    total = sum(n for _, n, _ in FILES)
    print(f"ASAP7（预测工艺，只供学习）：{len(FILES)} 个时序库，{total / 1e6:.1f} MB → {OUT.relative_to(ROOT)}")
    if check:
        for name, *_ in [*FILES, LICENSE]:
            print(f"  {url(name)}")
        return
    if OUT.exists() and (DEST / "SOURCE.txt").exists():
        print("  已经装好了；要重新下载，先删除这个目录。")
        return
    DEST.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))       # 不走代理，直连 GitHub
    (DEST / LICENSE[0]).write_bytes(fetch(*LICENSE, opener))
    texts = []
    for name, size, sha in FILES:
        data = fetch(name, size, sha, opener)
        texts.append((gzip.decompress(data) if name.endswith(".gz") else data).decode("latin-1"))
    text = join(texts)
    wrong = verify(text)
    if wrong:
        sys.exit(f"合成的库不对：{wrong}")
    part = OUT.with_suffix(".part")
    part.write_text(text, encoding="latin-1")
    lines = ["ASAP7 标准单元库 asap7sc7p5t，RVT，典型工艺角（0.70 V，25 °C），由 python3 tools/setup.py --asap7 下载并合成（只读数据，不要执行）。",
             "ASAP7 是预测工艺：没有工厂照它生产。许可证 BSD-3-Clause，原文见 LICENSE。", f"写本文件的日期：{datetime.date.today().isoformat()}", "",
             f"时序库  https://github.com/{FLOW[0]}  提交 {FLOW[1]}", *(f"  {size:>9}  {sha}  {FLOW[2]}/{name}" for name, size, sha in FILES),
             f"许可证  https://github.com/{CELL[0]}  提交 {CELL[1]}", f"  {LICENSE[1]:>9}  {LICENSE[2]}  {LICENSE[0]}", "",
             f"{OUT.name} 由上面五个文件合成：删掉 internal_power、leakage_power 等没有工具读的组，时间从 ps 换成 ns，电容从 fF 换成 pF，别的照抄。"]
    (DEST / "SOURCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    part.replace(OUT)
    cells = re.findall(r"^\s*cell\s*\(", text, re.M)
    print(f"完成：{len(cells)} 个单元，{OUT.stat().st_size / 1e6:.0f} MB；来源见 {(DEST / 'SOURCE.txt').relative_to(ROOT)}")


if __name__ == "__main__":
    main("--check" in sys.argv)
