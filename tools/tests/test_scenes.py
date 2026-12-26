#!/usr/bin/env python3
"""三维图的检查：文件齐不齐、文字有没有指到画面外面、大小合不合适；再把每个能转动的模型在浏览器里打开，随机转动、缩放、拆开、开关图层，不许报错，也不许变成一片空白。

    python3 -B test_scenes.py                    全部
    python3 -B test_scenes.py mosfet inv_cell    只试这几个
    python3 -B test_scenes.py --seed 7           换一组随机操作

需要 Chrome 或 Chromium（要能用 WebGL2）；没有就只查文件。渲染本身需要 Blender，这里用不到。
"""
from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/book")]
import scene  # noqa: E402

DRIVE = r"""
window.addEventListener('load', function () {
  var seed = SEED, out = [], errs = [], list = [].slice.call(document.querySelectorAll('.s3[data-w]')), i = 0;
  function rnd(n) { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return Math.floor(seed / 65536) % n; }
  window.addEventListener('error', function (e) { errs.push(e.message); });
  window.addEventListener('unhandledrejection', function (e) { errs.push('promise: ' + e.reason); });
  list.forEach(function (el) { try { LAB_WIDGETS.scene3d(el, JSON.parse(el.getAttribute('data-args'))); } catch (e) { errs.push('mount: ' + e.message); } });
  function seen(cv) {                                          // 画面里有多少不透明的像素
    var c = document.createElement('canvas'); c.width = 80; c.height = 60; var g = c.getContext('2d'); g.drawImage(cv, 0, 0, 80, 60);
    var d = g.getImageData(0, 0, 80, 60).data, n = 0; for (var k = 3; k < d.length; k += 4) if (d[k] > 60) n++; return n;
  }
  function next() {
    if (i >= list.length) { var p = document.createElement('pre'); p.id = 'result'; p.textContent = JSON.stringify(out); document.body.appendChild(p); return; }
    var el = list[i++], name = JSON.parse(el.getAttribute('data-args')).name, r = { name: name, ops: 0, errs: [], blank: 0, tags: 0, passes: 0 }, spin = el.querySelector('.s3-spin'), tries = 0;
    errs.length = 0;
    [].forEach.call(el.querySelectorAll('.s3-bar button:not(.s3-spin)'), function (b) { b.click(); r.ops++; });
    if (!spin) { r.still = true; out.push(r); return next(); }
    spin.click();
    (function wait() {
      var V = el.s3.viewer();
      if (!V) { if (++tries > 200 || errs.length) { r.errs = errs.slice(0, 3).concat(['模型没有打开']); out.push(r); return next(); } return setTimeout(wait, 50); }
      var cv = el.querySelector('canvas'), full = 0, first = V.st.step;
      V.finish(); full = seen(cv); if (full < 60) r.blank++;
      for (var k = 0; k < 24; k++) {
        var b = el.querySelectorAll('.s3-tools button, .s3-bar .seg button'), what = rnd(6);
        try {
          if (what === 0) V.turn(rnd(200) - 100, rnd(80) - 40); else if (what === 1) V.zoom(0.6 + rnd(10) / 10);
          else if (what === 2) { V.st.boom = rnd(101) / 100; V.change(); } else if (what === 3) cv.dispatchEvent(new KeyboardEvent('keydown', { key: ['ArrowLeft', 'ArrowUp', '+', '-', '0'][rnd(5)], bubbles: true }));
          else if (b.length) b[rnd(b.length)].click();
          V.finish(); r.ops++;
        } catch (x) { errs.push('throw: ' + x.message); }
      }
      [].forEach.call(el.querySelectorAll('.s3-layers button:not(.on)'), function (x) { x.click(); });
      V.st.boom = 0; V.st.tags = true; V.st.step = first; V.reset(); V.finish(); if (seen(cv) < full * 0.4) r.blank++;
      r.passes = V.passes(); r.tags = el.querySelectorAll('.s3-tags text').length;
      if (/NaN|undefined/.test(el.querySelector('.s3-tags').innerHTML)) errs.push('文字的位置算出了 NaN');
      r.errs = errs.slice(0, 3); spin.click(); out.push(r); setTimeout(next, 0);
    })();
  }
  setTimeout(next, 100);
});"""


def files(name: str, info: dict) -> list[str]:
    """不用浏览器就能查的。"""
    bad, out = [], scene.OUT
    total = 0
    for f in info["files"]:
        if not (out / f).exists():
            bad.append(f"缺 {f}")
        else:
            total += (out / f).stat().st_size
    if total > 700_000:
        bad.append(f"图片一共 {total / 1024:.0f} KB，太大")
    m = out / f"{name}.m3d.js"
    if info.get("model") and not m.exists():
        bad.append(f"缺 {m.name}")
    elif info.get("model") and m.stat().st_size > 400_000:
        bad.append(f"模型 {m.stat().st_size / 1024:.0f} KB，太大")
    n = max(1, len(info["steps"]))
    near = [k for k, s in enumerate(info["steps"], 1) if "near" in s]
    for k in range(1, n + 1):
        if not any(scene._shown(q, info, k) for q in info["labels"]):
            bad.append(f"第 {k} 步一处文字也没有")
    for q in info["labels"]:
        plain = any(q["steps"][0] <= k <= q["steps"][1] and k not in near for k in range(1, n + 1))
        if plain and not (-0.02 <= q["p"][0] <= 1.02 and -0.02 <= q["p"][1] <= 1.02):
            bad.append(f"“{q['t']}”指到了画面外面 {q['p']}")
        if not any(scene._shown(q, info, k) for k in range(1, n + 1)):
            bad.append(f"“{q['t']}”哪一步都看不见")
        if q["steps"][0] > n:
            bad.append(f"“{q['t']}”从第 {q['steps'][0]} 步开始，可是一共只有 {n} 步")
    if len(info["files"]) != n:
        bad.append(f"{n} 步，却有 {len(info['files'])} 张图")
    return bad


def main(argv: list[str]) -> int:
    seed = argv[argv.index("--seed") + 1] if "--seed" in argv else "1"
    names = [a for i, a in enumerate(argv) if not a.startswith("-") and (i == 0 or argv[i - 1] != "--seed")] or sorted(p.stem for p in scene.OUT.glob("*.json"))
    bad, infos = 0, {}
    for n in names:
        info = scene.load(n)
        if info is None:
            print(f"FAIL  {n}：没有渲染过")
            bad += 1
            continue
        infos[n] = info
        for m in files(n, info):
            bad += 1
            print(f"FAIL  {n}：{m}")
    try:
        from shot import chrome
        browser = chrome()
    except SystemExit as e:
        print(f"{'FAIL' if bad else 'PASS'}  {len(infos)} 个三维图，文件检查 {bad} 处不对；没有 Chrome，模型没有试（{e}）")
        return 1 if bad else 0
    app = (ROOT / "tools/book/app.js").read_text(encoding="utf-8")
    k = app.index("LAB.h = function")
    with tempfile.TemporaryDirectory(prefix="scenes-") as t:
        T = Path(t)
        (T / "3d").mkdir()
        scene.publish = lambda *_: None
        arts = []
        for n, info in infos.items():
            arts.append(f'<figure class="fig scene"><div class="art">{scene.art(n, info, None, "")[0]}</div></figure>')
            for f in [*info["files"], f"{n}.m3d.js"]:
                if (scene.OUT / f).exists():
                    shutil.copyfile(scene.OUT / f, T / "3d" / f)
        (T / "x.html").write_text(f"""<!doctype html><html lang="zh-CN" data-theme="light"><head><meta charset="utf-8"><style>{(ROOT / 'tools/book/theme.css').read_text(encoding='utf-8')}</style></head><body style="width:932px">{''.join(arts)}
<script>window.LAB = {{}}; window.LAB_WIDGETS = {{}};\n{app[k:app.index(chr(10) + '  };', k) + 5]}\n{(ROOT / 'src/widgets/scene3d.js').read_text(encoding='utf-8')}\n{DRIVE.replace('SEED', seed)}</script></body></html>""", encoding="utf-8")
        with tempfile.TemporaryDirectory() as prof:
            r = subprocess.run([browser, "--headless=new", "--enable-unsafe-swiftshader", "--use-angle=" + ("metal" if sys.platform == "darwin" else "swiftshader"), "--no-first-run", f"--user-data-dir={prof}",
                                "--window-size=932,1000", "--virtual-time-budget=600000", "--dump-dom", (T / "x.html").as_uri()], capture_output=True, text=True, timeout=900)
    m = re.search(r'<pre id="result">(.*?)</pre>', r.stdout, re.S)
    if not m:
        print("FAIL  浏览器没有跑完\n" + r.stderr[-800:])
        return 1
    ops = models = 0
    for q in json.loads(html.unescape(m.group(1))):
        ops += q["ops"]
        models += not q.get("still")
        what = q["errs"] + (["画面是空的"] if q["blank"] else []) + ([] if q.get("still") or q["tags"] else ["转动以后没有文字了"] if infos[q["name"]]["labels"] else [])
        if what:
            bad += 1
            print(f"FAIL  {q['name']}：" + "；".join(str(x)[:160] for x in what))
    print(f"{'FAIL' if bad else 'PASS'}  {len(infos)} 个三维图，{models} 个能转动，{ops} 次操作，{bad} 处不对")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
