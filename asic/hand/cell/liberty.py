"""把特征化的结果写成 Liberty 文件（.lib）。单位和 sky130 的库一样：ns、pF、nW、pJ。

    write([结果, …], 文件, corner)

表格模板里的点数要和表格一样多：ABC 会核对，不一样就当场退出。
延迟表的负载里，工具会把输出脚自己的电容也算进去（三态的位线上每个单元都有一份），所以三态输出的 index_2 要加上它。
"""
from __future__ import annotations

from pathlib import Path

from sim import CORNER

HEAD = """library ("hand_{corner}") {{
    technology("cmos");
    delay_model : "table_lookup";
    time_unit : "1ns";
    voltage_unit : "1V";
    leakage_power_unit : "1nW";
    current_unit : "1mA";
    pulling_resistance_unit : "1kohm";
    capacitive_load_unit(1.0, "pf");
    nom_process : 1.0;
    nom_temperature : {temp};
    nom_voltage : {vdd};
    default_max_transition : 1.5;
    default_operating_conditions : "{corner}";
    operating_conditions ("{corner}") {{ voltage : {vdd}; process : 1.0; temperature : {temp}; tree_type : "balanced_tree"; }}
    voltage_map("VPWR", {vdd}); voltage_map("VGND", 0.0); voltage_map("VPB", {vdd}); voltage_map("VNB", 0.0);
    input_threshold_pct_fall : 50.0; input_threshold_pct_rise : 50.0; output_threshold_pct_fall : 50.0; output_threshold_pct_rise : 50.0;
    slew_derate_from_library : 1.0;
    slew_lower_threshold_pct_fall : 20.0; slew_lower_threshold_pct_rise : 20.0; slew_upper_threshold_pct_fall : 80.0; slew_upper_threshold_pct_rise : 80.0;
    lu_table_template ("delay") {{ variable_1 : "input_net_transition"; variable_2 : "total_output_net_capacitance"; index_1("1, 2, 3, 4, 5"); index_2("1, 2, 3, 4, 5"); }}
    lu_table_template ("limit") {{ variable_1 : "related_pin_transition"; variable_2 : "constrained_pin_transition"; index_1("1, 2, 3"); index_2("1, 2, 3"); }}
    power_lut_template ("energy") {{ variable_1 : "input_transition_time"; variable_2 : "total_output_net_capacitance"; index_1("1, 2, 3, 4, 5"); index_2("1, 2, 3, 4, 5"); }}
    power_lut_template ("own") {{ variable_1 : "input_transition_time"; index_1("1, 2"); }}
"""


def nums(v, scale=1.0) -> str:
    return ", ".join(f"{x * scale:.6g}" for x in v)


def table(name: str, kind: str, i1, i2, rows, scale: float, pad: str) -> list[str]:
    return [f'{pad}{name} ("{kind}") {{', f'{pad}    index_1("{nums(i1)}");', f'{pad}    index_2("{nums(i2, 1e-3 if kind != "limit" else 1)}");',
            f"{pad}    values(" + ", \\\n            ".join(f'"{nums(r, scale)}"' for r in rows) + ");", f"{pad}}}"]


def cell(m: dict, area: float, pins: dict[str, str], seq: dict | None = None, func: dict[str, str] | None = None) -> list[str]:
    """seq：{"latch": [(IQ, enable, data)], "ff": [(IQ, clocked_on, next_state)], "clock": [时钟脚], "three": {输出: 三态条件}}；func：{输出: Liberty 的式子}"""
    seq, func = seq or {}, func or {}
    v = CORNER[m["corner"]][0]
    o = [f'    cell ("{m["cell"]}") {{', f"        area : {area:.4f};", f"        cell_leakage_power : {m['leak']:.6g};"]
    for q, en, d in seq.get("latch", []):
        o += [f'        latch ("{q}","{q}_N") {{ data_in : "{d}"; enable : "{en}"; }}']
    for q, ck, d in seq.get("ff", []):
        o += [f'        ff ("{q}","{q}_N") {{ clocked_on : "{ck}"; next_state : "{d}"; }}']
    for p, t in (("VGND", "primary_ground"), ("VPWR", "primary_power"), ("VNB", "pwell"), ("VPB", "nwell")):
        o += [f'        pg_pin ("{p}") {{ pg_type : "{t}"; voltage_name : "{p}"; }}']
    for p, way in pins.items():
        out = way in ("out", "tri")
        o += [f'        pin ("{p}") {{', f'            direction : "{"output" if out else "input"}";', '            related_power_pin : "VPWR"; related_ground_pin : "VGND";', "            max_transition : 1.5;"]
        if not out:
            o += [f"            capacitance : {m['cap'][p] / 1000:.6g};", f'            clock : "{"true" if p in seq.get("clock", []) else "false"}";']
            if p in m.get("narrow", {}):
                o += [f"            min_pulse_width_high : {m['narrow'][p] / 1000:.6g};"]
            if p in m.get("own", {}):                                          # 输出不动的时候，这只脚自己翻一次花的能量
                e = m["own"][p]
                o += ["            internal_power () {"]
                for n in ("rise", "fall"):
                    o += [f'                {n}_power ("own") {{ index_1("{nums(m["own_slews"])}"); values("{nums(e[n], 1e-3)}"); }}']
                o += ["            }"]
            for c in (c for c in m["checks"] if c["pin"] == p):
                o += ["            timing () {", f'                related_pin : "{c["clock"]}";', f'                timing_type : "{c["type"]}";']
                for n in ("rise", "fall"):
                    o += table(f"{n}_constraint", "limit", c["slews"], c["slews"], c[n], 1e-3, " " * 16)
                o += ["            }"]
        else:
            own = m.get("ocap", {}).get(p, 0.0)
            load = [x + own for x in m["loads"]]
            o += [f"            max_capacitance : {max(load) / 1000:.6g};", f'            function : "{func[p]}";']
            if own:
                o += [f"            capacitance : {own / 1000:.6g};"]
            if p in seq.get("three", {}):
                o += [f'            three_state : "{seq["three"][p]}";']
            for a in (a for a in m["arcs"] if a["out"] == p):
                o += ["            timing () {", f'                related_pin : "{a["in"]}";', f'                timing_type : "{a["type"]}";', f'                timing_sense : "{a["sense"]}";']
                for n in ("rise", "fall"):
                    o += table(f"cell_{n}", "delay", m["slews"], load, a[n]["delay"], 1e-3, " " * 16) + table(f"{n}_transition", "delay", m["slews"], load, a[n]["slew"], 1e-3, " " * 16)
                o += ["            }"]
            done = set()
            for a in (a for a in m["arcs"] if a["out"] == p):
                if a["in"] in done or (a["type"] == "three_state_enable" and a["sense"] == "negative_unate") or a["in"] == "DN":
                    continue                                                    # 选择的两相、数据的两相一起动，能量只记在一根上
                done.add(a["in"])
                o += ["            internal_power () {", f'                related_pin : "{a["in"]}";']
                for n in ("rise", "fall"):
                    # 量到的是减去外面负载以后的能量；自己那份电容（own）工具会按 ½CV² 另算一次，这里先扣掉
                    o += table(f"{n}_power", "energy", m["slews"], load, [[x - 0.5 * own * v * v for x in r] for r in a[n]["energy"]], 1e-3, " " * 16)
                o += ["            }"]
        o += ["        }"]
    return o + ["    }"]


def write(cells: list[list[str]], path: Path, corner: str) -> None:
    v, t = CORNER[corner]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEAD.format(corner=corner, vdd=v, temp=float(t)) + "\n".join("\n".join(c) for c in cells) + "\n}\n", encoding="utf-8")
