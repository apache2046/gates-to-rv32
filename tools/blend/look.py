#!/usr/bin/env python3
"""看一眼三维图放到页面上是什么样子（作者用）：图片加文字，或者能转动的模型，截成 PNG。

    python3 tools/blend/look.py mosfet                      图片和文字，浅色
    python3 tools/blend/look.py mosfet --dark --step 3
    python3 tools/blend/look.py mosfet --live --az 40 --el 20 --boom 0.6     可转动的版本，转到这个角度，拆开六成
    python3 tools/blend/look.py mosfet --draft              用 --draft 渲染的那一份
结果在 build/scenes/look-<名字>….png。--w 是书稿里 @scene 的 w=。
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/book")]
import scene  # noqa: E402
from figlib import defs_svg  # noqa: E402
from shot import chrome  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("name")
ap.add_argument("--w", type=float)
ap.add_argument("--step", type=int, default=1)
for f in ("dark", "live", "draft"):
    ap.add_argument(f"--{f}", action="store_true")
for f in ("az", "el", "boom", "zoom"):
    ap.add_argument(f"--{f}", type=float)
a = ap.parse_args()
if a.draft:
    scene.OUT = ROOT / "build/scenes"
info = scene.load(a.name)
if info is None:
    sys.exit(f"{a.name} 没有渲染过")
out = ROOT / "build/scenes"
out.mkdir(parents=True, exist_ok=True)
g = scene.geometry(info, a.w)
with tempfile.TemporaryDirectory(dir=out) as t:
    T = Path(t)
    (T / "3d").mkdir()
    scene.publish = lambda *_: None
    art, msgs = scene.art(a.name, info, a.w, "")
    for f in [*info["files"], f"{a.name}.m3d.js"]:
        if (scene.OUT / f).exists():
            shutil.copyfile(scene.OUT / f, T / "3d" / f)
    app = (ROOT / "tools/book/app.js").read_text(encoding="utf-8")
    k = app.index("LAB.h = function")                   # 页面脚本里只借用造节点的那个函数
    js = app[k:app.index("\n  };", k) + 5] + """
window.addEventListener('load', function () { document.querySelectorAll('.s3[data-w]').forEach(function (el) { LAB_WIDGETS[el.getAttribute('data-w')](el, JSON.parse(el.getAttribute('data-args'))); }); });"""
    wjs = (ROOT / "src/widgets/scene3d.js").read_text(encoding="utf-8")
    act = ""
    if a.live:
        sets = "".join(f"V.st.{k}={v};" for k, v in (("az", a.az), ("el", a.el), ("boom", a.boom), ("zoom", a.zoom)) if v is not None)
        act = f"""
window.addEventListener('load', function () {{ var s = document.querySelector('.s3'), n = 0; s.s3.open();
  var id = setInterval(function () {{ var V = s.s3.viewer(); if (!V) return; clearInterval(id); {sets} V.st.step = {a.step}; V.finish(); }}, 200); }});"""
    else:
        act = f"window.addEventListener('load', function () {{ var b = document.querySelectorAll('.s3-bar .seg button')[{a.step - 1}]; if (b) b.click(); }});"
    (T / "x.html").write_text(f"""<!doctype html><html lang="zh-CN" data-theme="{'dark' if a.dark else 'light'}"><head><meta charset="utf-8"><style>{(ROOT / 'tools/book/theme.css').read_text(encoding='utf-8')}
main {{ margin: 16px !important; padding: 0 !important; }} body {{ width: 932px; }}</style></head><body data-page="x" data-base="">{defs_svg()}<main><figure class="fig scene"><div class="art">{art}</div><figcaption><span class="no">图 1</span><span>{a.name}</span></figcaption></figure></main>
<script>window.LAB = window.LAB || {{}}; window.LAB_WIDGETS = {{}};\n{js}\n{wjs}\n{act}</script></body></html>""", encoding="utf-8")
    png = out / f"look-{a.name}{'-live' if a.live else ''}{'-dark' if a.dark else ''}{f'-{a.step}' if a.step > 1 else ''}.png"
    png.unlink(missing_ok=True)
    H = int(g["H"] + (270 if a.live else 170))
    with tempfile.TemporaryDirectory() as prof:
        r = subprocess.run([chrome(), "--headless=new", "--enable-unsafe-swiftshader", "--use-angle=metal" if sys.platform == "darwin" else "--use-angle=swiftshader", "--hide-scrollbars", "--no-first-run",
                            f"--user-data-dir={prof}", f"--window-size=932,{H}", "--force-device-scale-factor=1.5", "--virtual-time-budget=" + ("30000" if a.live else "3000"),
                            "--enable-logging=stderr", "--v=0", f"--screenshot={png}", (T / "x.html").as_uri()], capture_output=True, text=True, timeout=120)
    for line in r.stderr.split("\n"):
        if "CONSOLE" in line:
            print(line[-300:])
for m in msgs:
    print("注意：", m)
print(png if png.exists() else "截图失败\n" + r.stderr[-1500:])
