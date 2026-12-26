#!/usr/bin/env python3
"""页面检查：截图，并让浏览器自己量出排版问题。

    python3 tools/book/qa.py fsm                     检查 + 截图（浅色 1440 宽），切成一张张 PNG：build/qa/fsm-01.png …
    python3 tools/book/qa.py fsm --dark              深色
    python3 tools/book/qa.py fsm --only 3,4          只留第 3、4 张
    python3 tools/book/qa.py fsm --figs              只把这一页的图排在一起截图，看图最省事（--dark 同样可用）
    python3 tools/book/qa.py --check fsm comb …      只量不截图；不写章名就量全部页面
    python3 tools/book/qa.py fsm --width 1920        换个窗口宽度
    python3 tools/book/qa.py fsm --open              把提示、解答、深入这些折叠的块全部展开
    python3 tools/book/qa.py bits --clip "[data-w=bits]" --js "document.querySelectorAll('.bitbtn')[2].click()"
                                                     只截一个元素；--js 先在页面里运行一段代码（点按钮、填输入框），用来试部件

量的内容：横向溢出的块、SVG 里出界或互相压住的文字、伸出画布被裁掉的线条、没有载入的图片、控制台报错。需要 Chrome 或 Chromium；切图需要 Pillow。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT  # noqa: E402
from shot import chrome, shoot  # noqa: E402

QA = ROOT / "build" / "qa"

# 在页面里运行：量完把结果写进 <pre id="qa-out">，再用 --dump-dom 取出来
PROBE = r"""
<script>
window.addEventListener('load', function () { setTimeout(function () {
  var out = [], main = document.querySelector('main'), pr = document.querySelector('.page').getBoundingClientRect();
  function add(k, el, msg) { var h = el; while (h && !(h.id && /^(H2|H3|FIGURE|SECTION|DIV)$/.test(h.tagName))) { h = h.previousElementSibling || h.parentElement; } out.push([k, (h && h.id) || '', msg]); }
  document.querySelectorAll('.page > *, .lab .in > *, .box > *, .col > *').forEach(function (e) {
    var r = e.getBoundingClientRect(); if (r.width && r.right > pr.right + 3) add('溢出', e, e.tagName + '.' + e.className + ' 比正文宽 ' + Math.round(r.right - pr.right) + 'px'); });
  document.querySelectorAll('.tbl, .code pre, .term pre, .fig .art').forEach(function (e) { if (e.scrollWidth > e.clientWidth + 2 && e.offsetParent && !e.closest('details:not([open])')) add('横向滚动', e, (e.className || e.tagName) + ' 内容宽 ' + e.scrollWidth + '，可见 ' + e.clientWidth); });
  document.querySelectorAll('.page img').forEach(function (e) { if (e.complete && !e.naturalWidth) add('图片', e, e.getAttribute('src')); });
  document.querySelectorAll('figure.fig svg').forEach(function (s) {
    var S = s.getBoundingClientRect(); if (!S.width) return;
    var ts = [].slice.call(s.querySelectorAll('text')).map(function (t) { var r = t.getBoundingClientRect(); return { r: r, t: t.textContent, w: getComputedStyle(t).fontSize, over: /w-val|w-xt|c-qt|w-tick/.test(t.getAttribute('class') || '') }; }).filter(function (x) { return x.t.trim() && x.r.width; });
    ts.forEach(function (x) { if (x.r.left < S.left - 2 || x.r.right > S.right + 2 || x.r.top < S.top - 2 || x.r.bottom > S.bottom + 2) add('图中文字出界', s, x.t); });
    var cut = null;                                   // 线条和方块伸到画布外面，会被悄悄裁掉
    s.querySelectorAll('path,line,rect,circle,ellipse,polygon,polyline,image').forEach(function (e) {
      if (e.closest('defs,marker,clipPath,pattern,symbol,mask,[clip-path]') || e.closest('svg') !== s) return;
      var c = getComputedStyle(e), r = e.getBoundingClientRect(), b = e.getAttribute('data-obj');
      if (b) { b = b.split(' ').map(Number); r = { left: r.left + b[0] * r.width, right: r.left + b[2] * r.width, top: r.top + b[1] * r.height, bottom: r.top + b[3] * r.height, width: r.width, height: r.height }; }      // 三维图：四周淡淡的影子伸出去没关系，东西本身不行
      if (c.display === 'none' || c.visibility === 'hidden' || c.opacity === '0' || (c.fill === 'none' && c.stroke === 'none') || c.fill === 'transparent' || (!r.width && !r.height)) return;
      var o = Math.max(S.left - r.left, r.right - S.right, S.top - r.top, r.bottom - S.bottom);
      if (o > 4 && (!cut || o > cut[0])) cut = [o, e.tagName + ' ' + (e.getAttribute('class') || '')]; });
    if (cut) add('图形出界', s, cut[1] + ' 超出画布 ' + Math.round(cut[0]) + 'px，会被裁掉');
    for (var i = 0; i < ts.length; i++) for (var j = i + 1; j < ts.length; j++) {
      var a = ts[i].r, b = ts[j].r, ox = Math.min(a.right, b.right) - Math.max(a.left, b.left), oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ox > 3 && oy > 4 && ox * oy > 0.18 * Math.min(a.width * a.height, b.width * b.height) && !(ts[i].over && ts[j].over)) add('图中文字相压', s, ts[i].t + ' × ' + ts[j].t);
    }
  });
  var p = document.createElement('pre'); p.id = 'qa-out'; p.textContent = JSON.stringify({ h: document.documentElement.scrollHeight, issues: out }); document.body.appendChild(p);
}, 350); });
</script>
"""


def page_file(name: str) -> Path:
    if name == "index":
        return ROOT / "index.html"
    if name.endswith(".html"):
        return ROOT / name
    st = ROOT / "build" / "pages" / f"{name}.json"
    if not st.exists():
        sys.exit(f"没有构建过 {name}（先运行 python3 tools/book/build.py {name}）")
    return ROOT / "book" / json.loads(st.read_text(encoding="utf-8"))["file"]


OPEN = False                       # --open：把折叠的块全部展开再量、再截图


PART = 12                          # 太长的页面分几段拍，一段这么多张：Chrome 一次拍不了一万六千像素以下的部分


def variant(src: Path, dark: bool, probe: bool, figs: bool, js: str = "", clip: str = "", shift: int = 0) -> Path:
    """做一份临时页面放在原页面旁边（相对路径才不会失效）：强制深色、加探针、或者只留下图。"""
    t = src.read_text(encoding="utf-8")
    if dark:
        t = t.replace('<html lang="zh-CN" data-theme="light">', '<html lang="zh-CN" data-theme="dark">')
        t = re.sub(r"<script>\(function\(\)\{try\{var t=localStorage.*?</script>", "", t, count=1, flags=re.S)
    else:
        t = re.sub(r"<script>\(function\(\)\{try\{var t=localStorage.*?</script>", "", t, count=1, flags=re.S)
    if OPEN:
        t = re.sub(r"<details(?![^>]*\bopen\b)", "<details open", t)
    if figs:
        found = re.findall(r"<figure.*?</figure>", t, re.S)
        head = t[:t.index("<main>") + len("<main>")]
        t = head + '<article class="page">' + "\n".join(found) + "</article></main></body></html>"
        t = t.replace("</style>", ".topbar,.side,.rail{display:none!important} main{margin:0!important;padding:20px!important} .page{max-width:none;display:grid;grid-template-columns:1fr 1fr;gap:16px;align-items:start} figure{margin:0}\n</style>", 1)
    if js or clip:
        only = (f"var e=document.querySelector({json.dumps(clip)});document.title=e?'ok':'none';if(e){{var c=e.closest('.widget,figure,.lab,.ex')||e;"
                "var st=[].slice.call(document.querySelectorAll('main style')).concat([].slice.call(document.querySelectorAll('svg')).filter(function(s){return s.querySelector('marker')&&!s.closest('main');}));document.body.innerHTML='';st.forEach(function(x){document.body.appendChild(x);});document.body.className='';document.body.style.cssText='margin:0;padding:24px;width:940px';document.body.appendChild(c);}"
                if clip else "")
        t = t.replace("</body>", f"<script>window.addEventListener('load',function(){{setTimeout(function(){{try{{{js}}}catch(x){{document.body.prepend('脚本出错：'+x.message)}}{only}}},250);}});</script></body>")
    if shift:
        t = t.replace("</head>", f"<style>body{{position:relative;top:-{shift}px}} .topbar,.side,.rail{{visibility:hidden}}</style></head>", 1)
    if probe:
        t = t.replace("</body>", PROBE + "</body>")
    tmp = src.with_name(f".qa-{src.stem}-{os.getpid()}{'-dark' if dark else ''}{'-figs' if figs else ''}.html")     # 带进程号：几个人可以同时检查同一页
    tmp.write_text(t, encoding="utf-8")
    return tmp


def measure(src: Path, dark: bool, width: int) -> dict:
    tmp = variant(src, dark, True, False)
    try:
        with tempfile.TemporaryDirectory() as profile:
            r = subprocess.run([chrome(), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}", f"--window-size={width},1200",
                                "--virtual-time-budget=6000", "--dump-dom", tmp.resolve().as_uri()], capture_output=True, text=True, timeout=180)
    finally:
        tmp.unlink(missing_ok=True)
    m = re.search(r'<pre id="qa-out">(.*?)</pre>', r.stdout, re.S)
    if not m:
        return {"h": 4000, "issues": [["脚本", "", "页面脚本没有跑完（看浏览器控制台）"]]}
    return json.loads(html.unescape(m.group(1)))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--figs", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--js", default="")
    ap.add_argument("--clip", default="")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--tile", type=int, default=1300)
    a = ap.parse_args()
    global OPEN
    OPEN = a.open
    QA.mkdir(parents=True, exist_ok=True)
    ids = a.ids or sorted(p.stem for p in (ROOT / "build" / "pages").glob("*.json"))
    total = 0
    for name in ids:
        src = page_file(name)
        m = measure(src, a.dark, a.width)
        total += len(m["issues"])
        print(f"{name}: 页面高 {m['h']}px，{len(m['issues'])} 处排版问题")
        for kind, where, msg in m["issues"]:
            print(f"  ⚠ {kind}　#{where}　{msg[:150]}")
        if a.check:
            continue
        try:
            from PIL import Image, ImageChops
        except ImportError:                       # 系统的 Python 没有 Pillow：换成课程目录里那份虚拟环境再运行一次
            venv = ROOT / ".tools" / "qa-venv" / "bin" / "python"
            if not venv.exists() or Path(sys.prefix) == venv.parents[1]:
                sys.exit("截图要用 Pillow：python3 -m venv .tools/qa-venv，再用 .tools/qa-venv/bin/pip install pillow")
            return subprocess.run([str(venv), "-B", *sys.argv]).returncode
        tag = name + ("-open" if a.open else "") + ("-clip" if a.clip else "") + ("-dark" if a.dark else "") + ("-figs" if a.figs else "") + (f"-w{a.width}" if a.width != 1440 else "")
        for old in QA.glob(f"{tag}-[0-9][0-9].png"):
            old.unlink()
        full = QA / f"{tag}-full.png"
        step = a.tile * PART
        height = 2600 if a.clip else 16000 if a.figs else m["h"] + 40
        keep, n = {int(x) for x in a.only.split(",") if x}, 0
        for start in range(0, height, step):
            if keep and not any(start // a.tile < k <= (start + step) // a.tile for k in keep):
                n += PART
                continue
            tmp = variant(src, a.dark, False, a.figs, a.js, a.clip, start)
            try:
                shoot(tmp, full, 1000 if a.clip else a.width, min(step, height - start))
            finally:
                tmp.unlink(missing_ok=True)
            img = Image.open(full).convert("RGB")
            end = img.height
            if start + step >= height:                 # 最后一段：把下面空白的部分去掉
                bg = Image.new("RGB", img.size, img.getpixel((img.width - 4, img.height - 4)))
                box = ImageChops.difference(img, bg).crop((0 if a.clip else img.width // 3, 0, img.width - (0 if a.clip else 260), img.height)).getbbox()
                end = min(img.height, (box[3] if box else img.height) + 30)
            for top in range(0, end, a.tile):
                n += 1
                if not keep or n in keep:
                    img.crop((0, top, img.width, min(top + a.tile, end))).save(QA / f"{tag}-{n:02d}.png")
            full.unlink()
        print(f"  截图 {n} 张：{(QA / tag).relative_to(ROOT)}-01.png …")
    if a.check and len(ids) > 1:
        print(f"共 {len(ids)} 页，{total} 处排版问题")
    return 1 if a.check and total else 0


if __name__ == "__main__":
    shutil.rmtree(QA / "tmp", ignore_errors=True)
    sys.exit(main())
