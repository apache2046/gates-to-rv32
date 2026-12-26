"""付钱之前：要花多少，购物车里的东西对不对。

    python3 order.py                       做 1 块和 5 块，零件要多少钱，实际要买多少只
    python3 order.py --cart data/cart.csv  购物车（编号,数量）和板子的零件表对一遍，照做 5 块算
零件表是 pcb/g1/out/fab/g1-bom.csv，从板子的文件来；价钱、最少买几只，是 data/shop.csv 里那一天的网页。
"""
import csv
import math
import sys
from pathlib import Path

from show import answer, given, option, table

HERE = Path(__file__).resolve().parent
BOM = HERE.parent / "g1" / "out" / "fab" / "g1-bom.csv"
SPARE = 0.02                                      # 单价不到两美分的小零件，每种多备十只：掉在地上就找不着了
# 商店写的封装 -> 板子上焊盘图形的名字里应当有的字。只写“SMD”“Through Hole”的插座，名字里看不出尺寸，只能对型号
FITS = {"QFN-48-EP(7x7)": "QFN-48", "SOIC-8-208mil": "SOIC-8_5.3", "SOP-8": "SOIC-8_3.9", "LQFP-64(10x10)": "LQFP-64",
        "WSON-6-EP(2x2)": "WSON-6", "SOT-23-5": "SOT-23-5", "SOT-23-6": "SOT-23-6", "SOT-23-6L": "SOT-23-6", "SOT-23": "SOT-23",
        "TSSOP-14": "TSSOP-14", "SMD3225-4P": "", "SMD5050-6P": "5050-6", "SMD3528-4P": "3528", "0402": "_0402", "0603": "_0603", "0805": "_0805", "1206": "_1206"}


def rows(f):
    with open(f, encoding="utf-8") as h:
        return list(csv.DictReader(t for t in h if not t.startswith("#")))


def shop():
    out = {}
    for r in rows(HERE / "data" / "shop.csv"):
        r["价钱"] = [(int(n), float(p)) for n, p in (x.split(":") for x in r["价钱"].split())]
        out[r["编号"]] = r
    return out


def need(line, boards):
    """这一种要几只：板子上用的，加上备用的。"""
    return int(line["Quantity"]) * boards + (10 if float(line["Unit USD"]) < SPARE else 0)


def bill(item, want):
    """要 want 只，实际得买几只，一共多少钱：不能少于最少的数，只能一份一份地买，买得多单价低。"""
    n = max(int(item["最少"]), math.ceil(want / int(item["一份"])) * int(item["一份"]))
    price = [p for k, p in item["价钱"] if k <= n][-1]
    return n, n * price


def cost(boards):
    """(用掉几只, 用掉的值多少钱, 买几只, 买的一共多少钱, 最贵的几种)"""
    item, used, worth, bought, paid, dear = shop(), 0, 0.0, 0, 0.0, []
    for line in rows(BOM):
        q = int(line["Quantity"]) * boards
        n, money = bill(item[line["LCSC Part #"]], need(line, boards))
        used, worth, bought, paid = used + q, worth + q * float(line["Unit USD"]), bought + n, paid + money
        dear.append((money, line["Comment"]))
    return used, worth, bought, paid, sorted(dear, reverse=True)


def cart(f, boards):
    """购物车里不对的地方，一句一条。"""
    item, bom = shop(), {r["LCSC Part #"]: r for r in rows(BOM)}
    have = {r["编号"].strip(): int(r["数量"]) for r in rows(f)}
    bad = []
    for code, n in have.items():
        if code not in item:
            bad.append(f"{code}：不认识这个编号，去商店的网页上看清楚它是什么")
        elif n % int(item[code]["一份"]) or n < int(item[code]["最少"]):
            bad.append(f"{code} {item[code]['型号']}：{n} 只买不了，最少 {item[code]['最少']} 只，每次加 {item[code]['一份']} 只")
    extra = [c for c in have if c in item and c not in bom]
    for code, line in bom.items():
        want, who = need(line, boards), line["Designator"].split(",")[0] + ("…" if "," in line["Designator"] else "")
        name = line["Comment"] if line["Comment"] != "*" else line["Manufacturer Part"]
        if code in have:
            if have[code] < want:
                bad.append(f"{who} {name}：要 {want} 只，只买了 {have[code]} 只")
            continue
        other = next((c for c in extra if stands_for(item[c], line)), None)
        if other is None:
            bad.append(f"{who} {name}：没有买")
            continue
        extra.remove(other)
        fits = FITS.get(item[other]["封装"])
        if fits is not None and fits not in line["Footprint"]:
            bad.append(f"{who} {name}：买的 {item[other]['型号']} 是 {item[other]['封装']}，板上的焊盘是 {line['Footprint']}，焊不上去")
        else:
            bad.append(f"{who} {name}：买的 {item[other]['型号']} 不是 {line['Manufacturer Part']}，焊得上去；换了型号，手册要重新看一遍")
    return bad + [f"{c} {item[c]['型号']}：板子上用不到" for c in extra]


KIND = {"TLV75533PDBVR": "TLV75533PDRV", "19-217/GHC-YR1S2/3T": "green", "KT-0603R": "green", "KT-0603YG": "green", "CL05B104KO5NNNC": "100n",
        "TPAPX803S-29SA": "APX803S-29SA", "LY68L6400SLIT": "APS6404L-3SQR-SN", "XL-3528RGBW-HM": "RGB", "0603WAF0000T5E": "10"}


def stands_for(item, line):
    """这一样东西，看型号像是拿来当零件表里的哪一种用的。"""
    return KIND.get(item["型号"]) == line["Comment"]


def main():
    if given("cart"):
        boards = int(option("boards", 5))
        bad = cart(HERE / given("cart"), boards)
        for b in bad:
            print(f"  {b}")
        print(f"{'FAIL' if bad else 'PASS'}  {given('cart')}，做 {boards} 块：{len(bad)} 处要改")
        sys.exit(1 if bad else 0)
    got = {n: cost(n) for n in (1, 5)}
    boards = rows(HERE / "data" / "boards.csv")
    none = [r["型号"] for c, r in shop().items() if int(r["库存"]) == 0 and any(c == x["LCSC Part #"] for x in rows(BOM))]
    if answer({"cost": {n: list(c[:4]) for n, c in got.items()}, "kinds": len(rows(BOM)), "boards": boards, "none": none,
               "dear": got[5][4][:6]}):
        return
    table(("", "用掉几只", "值多少美元", "得买几只", "付多少美元", "平均一块"),
          [(f"做 {n} 块", u, f"{w:.2f}", b, f"{p:.2f}", f"{p / n:.2f}") for n, (u, w, b, p, _) in got.items()])
    print(f"  {len(rows(BOM))} 种零件。单价不到两美分的，每种多备 10 只。最贵的：" +
          "，".join(f"{name} {money:.0f}" for money, name in got[5][4][:4]) + " 美元（5 块的）")
    if none:
        print("  那一天没有货的：" + "、".join(none))
    table(("五块空板", "", "美元"), [(r["厂家"], r["做法"], r["美元"]) for r in boards], left=(0, 1))


if __name__ == "__main__":
    main()
