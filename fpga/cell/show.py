"""看清一张查找表：网表里的真值表，和它在位流里的样子。

    python3 show.py luts build/lut_demo.json        网表里每张 SB_LUT4 的真值表，和它的四个输入各接谁
    python3 show.py tile build/lut_demo.asc         位流里用到的每个逻辑块：真值表、触发器的设置、有几位管连线
    python3 show.py bits build/lut_demo.asc --json  一个逻辑块的 864 个配置位各管什么（给网页画图用）

位流的格式来自 Project IceStorm：asc 是它的文本写法，每个逻辑块 16 行 × 54 位。
"""
import json
import re
import shutil
import sys
from pathlib import Path


def icebox():
    """IceStorm 自己的数据库，随工具一起装好了。"""
    here = Path(shutil.which("icebox_explain") or sys.exit("找不到 icebox_explain")).resolve().parent
    for d in (here, here.parent / "libexec", here.parent / "share" / "icebox"):
        if (d / "icebox.py").exists():
            sys.path.insert(0, str(d))
            import icebox as lib
            return lib
    sys.exit("找不到 icebox.py")


def luts(path: str) -> None:
    top = next(iter(m for m in json.loads(Path(path).read_text(encoding="utf-8"))["modules"].values() if "top" in m["attributes"]))
    name = {"0": "0", "1": "1"}
    for n, w in sorted(top["netnames"].items(), key=lambda kv: (kv[1].get("hide_name", 0), len(kv[0])), reverse=True):
        for i, b in enumerate(w["bits"]):
            name[b] = n if len(w["bits"]) == 1 else f"{n}[{i}]"
    for c in top["cells"].values():
        if c["type"] != "SB_LUT4":
            continue
        init, pin = int(c["parameters"]["LUT_INIT"], 2), {p: name[c["connections"][p][0]] for p in ("I3", "I2", "I1", "I0", "O")}
        print(f"输出 {pin['O']}：LUT_INIT = 16'h{init:04x}    I3 = {pin['I3']}  I2 = {pin['I2']}  I1 = {pin['I1']}  I0 = {pin['I0']}")
        for g in range(3, -1, -1):
            four = " ".join(str(init >> (g * 4 + k) & 1) for k in range(3, -1, -1))
            print(f"    I3 I2 = {g >> 1} {g & 1} 的四格（I1 I0 = 11 10 01 00）：{four}   → {init >> (g * 4) & 15:x}")


def tiles(path: str):
    """asc 文件里的每个逻辑块：((x, y), 16 行位)"""
    for m in re.finditer(r"^\.logic_tile (\d+) (\d+)\n((?:[01]{54}\n){16})", Path(path).read_text(), re.M):
        yield (int(m[1]), int(m[2])), m[3].split()


def usage(lib, x: int, y: int) -> dict[tuple[int, int], str]:
    """这个逻辑块的每一位归谁管：lut 真值表，ff 触发器和进位的设置，wire 连线，misc 其他"""
    ic = lib.iceconfig()
    ic.setup_empty_1k()
    out = {}
    for bits, kind, *_ in ic.tile_db(x, y):
        for i, b in enumerate(bits):
            m = re.match(r"!?B(\d+)\[(\d+)\]", b)
            k = ("lut" if i in LUT_POS else "ff") if kind.startswith("LC_") else "wire" if kind in ("buffer", "routing") else "misc"
            out[int(m[1]), int(m[2])] = k
    return out


LUT_POS = {4, 14, 15, 5, 6, 16, 17, 7, 3, 13, 12, 2, 1, 11, 10, 0}        # 一个逻辑单元的 20 位里，真值表是这 16 位


def wired(rows: list[str]) -> bool:
    """有没有线接进这个逻辑块的单元。没有的话，它只是工具放在那里的一个恒为 0 的源"""
    return any(r[k] == "1" for r in rows for k in range(26, 36))


def tile(path: str) -> None:
    lib = icebox()
    for (x, y), rows in tiles(path):
        cells = [lib.get_lutff_bits(rows, i) for i in range(8)]
        used = [i for i in range(8) if "1" in cells[i]]
        if not used or not wired(rows):
            continue
        kind = usage(lib, x, y)
        ones = {k: sum(rows[r][c] == "1" for (r, c), v in kind.items() if v == k) for k in ("lut", "ff", "wire", "misc")}
        print(f"逻辑块（{x}, {y}）：864 位里有 {sum(r.count('1') for r in rows)} 位是 1，其中连线 {ones['wire']} 位")
        for i in used:
            table, (carry, ff, sr, asr) = lib.get_lutff_lut_bits(rows, i), lib.get_lutff_seq_bits(rows, i)
            print(f"    第 {i} 个单元  真值表 {''.join(reversed(table))} = {int(''.join(reversed(table)), 2):04x}  进位 {carry}  触发器 {ff}  复位成 {sr}  异步复位 {asr}")


def bits(path: str) -> None:
    lib = icebox()
    pick = max(tiles(path), key=lambda t: sum(r.count("1") for r in t[1]))
    kind = usage(lib, *pick[0])
    count = {k: sum(v == k for v in kind.values()) for k in ("lut", "ff", "wire", "misc")}
    print(json.dumps({"at": pick[0], "rows": pick[1], "kind": ["".join({"lut": "L", "ff": "F", "wire": "W", "misc": "M"}.get(kind.get((r, c), ""), " ") for c in range(54)) for r in range(16)],
                      "count": count}))


def flip(path: str) -> None:
    """把真值表里的一位翻过来，写回原来的文件：用来检查测试台"""
    lib = icebox()
    for (x, y), rows in tiles(path):
        for i in range(8):
            if "1" not in lib.get_lutff_lut_bits(rows, i) or not wired(rows):
                continue
            r, c = next((2 * i + k // 10, 36 + k % 10) for k in sorted(LUT_POS) if rows[2 * i + k // 10][36 + k % 10] == "1")
            new = rows[:]
            new[r] = rows[r][:c] + "0" + rows[r][c + 1:]
            text = Path(path).read_text()
            Path(path).write_text(text.replace("\n".join(rows), "\n".join(new), 1))
            print(f"逻辑块（{x}, {y}）第 {i} 个单元的真值表改错一位")
            return


def tidy(path: str) -> None:
    """icebox_vlog 把端口又声明了一遍，Icarus 不接受：从 wire / reg 那几行里去掉端口的名字"""
    head, body = Path(path).read_text(encoding="utf-8").split(");\n", 1)
    ports, lines = set(re.findall(r"(?:input|output)\s+(\w+)", head)), []
    for line in body.split("\n"):
        m = re.match(r"(wire|reg) (.*);$", line)
        if m:
            names = m[2].split(", ")
            for n in names:
                if m[1] == "reg" and n.split()[0] in ports:            # “reg q = 0;”：这个输出端口自己就是寄存器
                    head = re.sub(rf"\boutput {n.split()[0]}\b", f"output reg {n}", head)
            names = [n for n in names if n.split()[0] not in ports]
            line = f"{m[1]} {', '.join(names)};" if names else ""
        lines.append(line)
    Path(path).write_text(head + ");\n" + "\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    {"luts": luts, "tile": tile, "bits": bits, "flip": flip, "tidy": tidy}[sys.argv[1]](sys.argv[2])
