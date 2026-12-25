"""《比较、移位与 ALU》（alu）的数据图：ALU 的面积花在哪里，再加几种运算要多花多少。"""
import json

import chart
from genlib import chart_figure, gen, run, table

LAB = "labs/alu"


@gen("alu_parts")
def alu_parts(pg, pos, kw, cap):
    """每一部分单独综合，数晶体管（make area-parts）。"""
    rows = json.loads(run("make -s area-parts JSON=1", LAB).out.splitlines()[-1])
    zh = {"part_shift": "三种移位", "part_add": "加减和比较", "part_select": "结果选择和译码", "part_logic": "与、或、异或"}
    total = sum(r["transistors"] for r in rows)
    share = {r["part"]: r["transistors"] / total for r in rows}
    # 正文说：移位接近一半，加减和选择各占五分之一上下，按位逻辑最小
    if not (0.40 < share["part_shift"] < 0.52 and 0.17 < share["part_select"] < 0.26 and 0.17 < share["part_add"] < 0.26 and share["part_logic"] < 0.14):
        return pg.error(f"alu_parts：各部分的比例 {share} 和正文的说法对不上")
    c = chart.hbar_chart([(zh[r["part"]], r["transistors"]) for r in rows], title="alu.sv 各部分的晶体管数（估计）", unit=" 个", w=620)
    return chart_figure(pg, [c], cap, ["部分", "晶体管", "占比"],
                        [[zh[r["part"]], f"{r['transistors']}", f"{100 * share[r['part']]:.1f}%"] for r in rows], ident="alu_parts")


@gen("alu_plus")
def alu_plus(pg, pos, kw, cap):
    """在 10 种运算之外各加一组，比原来多出多少晶体管和查找表（make area-plus）。"""
    rows = json.loads(run("make -s area-plus JSON=1", LAB).out.splitlines()[-1])
    base = rows[0]
    if any(base["params"].values()):
        return pg.error("alu_plus：第一行应当是什么都不加的版本")
    what = {"INVLOGIC": ("andn、orn、xnor", "没有新的运算电路：把“b 取反”挪到逻辑运算前面，一套两用"),
            "MINMAX": ("min、max、minu、maxu", "比较是现成的，只多一排 32 个二选一，外加选择器多一路"),
            "CLZ": ("clz（前导零的个数）", "新电路，但结果只有 6 位"),
            "CPOP": ("cpop（1 的个数）", "新电路：把 32 个一位数加起来"),
            "ROTATE": ("rol、ror（循环移位）", "又添了一整套五层的选择器。要是移位器本来就共用一套，便宜得多")}
    out, more = [], {}
    for r in rows[1:]:
        key = next(k for k, v in r["params"].items() if v)
        more[key] = r["transistors"] - base["transistors"]
        pct = 100 * more[key] / base["transistors"]
        out.append([what[key][0], f"+{more[key]}", f"+{pct:.0f}%", f"{r['lut'] - base['lut']:+d}".replace("-", "−"), what[key][1]])
    # 正文说：最便宜的是取反一族，最贵的是循环移位，差好几倍
    if not (more["INVLOGIC"] == min(more.values()) and more["ROTATE"] == max(more.values()) and more["ROTATE"] > 4 * more["INVLOGIC"]):
        return pg.error(f"alu_plus：{more} 和正文的说法对不上")
    head = ["加上什么", "晶体管", "比原来", "iCE40 查找表", "钱花在哪"]
    return table(head, out, align=".rrr.") + (
        f'<p class="runcap">每行单独加、单独综合，和什么都不加的版本比（{base["transistors"]} 个晶体管，{base["lut"]} 个查找表）。'
        "查找表那一列有一个负数：综合器每次都重新组织整块逻辑，几个百分点以内的差别说明不了什么。数据来自 <code>make area-plus</code>。</p>")
