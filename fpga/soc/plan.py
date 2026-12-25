"""系统布局以后的样子：每个用掉的格子一小块，按模块上色。

    python3 plan.py ecp5-25 build/x.json -o build/x.svg          画成图（用浏览器打开）
    python3 plan.py ecp5-25 build/x.json --text build/x.report   只打印：用了多少，最高能跑多快
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import fpga_view as fv  # noqa: E402

# 先写的先匹配
GROUPS = [("取指：I-cache、分支预测、队列", r"^u_soc\.u_core\.u_fetch"), ("装入写出：D-cache", r"^u_soc\.u_core\.u_lsu"), ("控制寄存器、异常", r"^u_soc\.u_core\.u_csr"),
          ("流水线的其余部分", r"^u_soc\.u_core"), ("RAM 和总线", r"^u_soc\.(u_ram|g_two|u_bridge|u_xbar)"), ("外设", r"^u_soc\.u_|^u_por")]
# 换成小处理器的时候
SMALL = [("处理器 core_multi", r"^u_soc\.(u_core|ret)"), ("RAM 和总线", r"^u_soc\.(u_ram|g_two|u_bridge|u_xbar|apb|p[a-z]+_|mem)"), ("串口", r"^u_soc\.u_uart"), ("其他外设", r"^u_soc|^u_por")]
NAMES = [("TRELLIS_COMB", "查找表"), ("ICESTORM_LC", "逻辑单元"), ("LUT4", "查找表"), ("TRELLIS_FF", "触发器"), ("DFF", "触发器"), ("DP16KD", "块 RAM"), ("ICESTORM_RAM", "块 RAM"), ("BSRAM", "块 RAM"),
         ("MULT18X18D", "乘法器"), ("ICESTORM_DSP", "乘法器")]


def main() -> int:
    chip, placed = sys.argv[1], Path(sys.argv[2])
    if "--text" in sys.argv:
        r = json.loads(Path(sys.argv[sys.argv.index("--text") + 1]).read_text(encoding="utf-8"))
        for k, name in NAMES:
            u = r["utilization"].get(k)
            if u and u["used"]:
                print(f"{name}  {u['used']} / {u['available']}（{100 * u['used'] / u['available']:.0f}%）")
        print(f"最高频率 {min(f['achieved'] for f in r['fmax'].values()):.1f} MHz")
        return 0
    cs = fv.cells(placed)
    groups = SMALL if any("u_core.u_core" in c["name"] for c in cs) else GROUPS
    svg = fv.draw(chip, cs, groups, px=12 if chip.startswith("ecp5") else 15)
    out = Path(sys.argv[sys.argv.index("-o") + 1])
    out.write_text(svg.replace(">", ">" + fv.STYLE, 1), encoding="utf-8")
    for color, (name, lut, ff, hard) in zip("蓝橙青黄粉绿"[:len(groups)] + "灰", fv.usage(cs, groups)):
        print(f"{color}  {name}：查找表 {lut}，触发器 {ff}，硬块 {hard}")
    print(f"写到 {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
