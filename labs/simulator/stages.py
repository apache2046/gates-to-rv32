"""四份写错的测试台，看它们各死在哪一步：编译、展开，还是运行。

    python3 -B stages.py
"""
from lab import pad, run

for name in ("st_syntax", "st_elab", "st_run", "st_quiet"):
    code, out = run(["iverilog", "-g2012", "-s", "tb_st", "-o", "build/st.vvp", "counter.sv", f"bugs/{name}.sv"])
    if code:
        step = "展开" if "during elaboration" in out else "编译"
        note = out.split("\n")[0]
    else:
        step = "运行"
        code, out = run(["vvp", "-n", "build/st.vvp"], timeout=3)
        note = "3 秒还没有结束，只好停掉它" if code == 124 else f"自己结束了，打印了 {len(out.split())} 个字，退出码 {code}"
    print(f"{pad(f'bugs/{name}.sv', 20)} 停在{step}　{note}")
