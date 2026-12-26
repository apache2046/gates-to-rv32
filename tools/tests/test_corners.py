#!/usr/bin/env python3
"""拧到头测试：把网页里每个部件的滑块拧到最小、正中、最大（各种搭配都试），下拉框和按钮挨个换一遍，每一次都看版面有没有坏：
数字撑出它的小格子，图里的文字跑出画布，两处文字叠在一起，东西比部件还宽。

    python3 -B test_corners.py                    全部已经生成的页面
    python3 -B test_corners.py silicon cache1     只试这几页
    python3 -B test_corners.py --break silicon    故意把数字的小格子改窄：必须查得出来

它和乱按测试（test_widgets.py）各管一半：那边看会不会报错，这边看会不会难看。需要 Chrome 或 Chromium；没有就跳过。
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools" / "book")]

LOOK = r"""
<script>
window.alert = window.print = function () {}; window.confirm = function () { return true; }; window.prompt = function () { return '12'; }; window.open = function () { return null; };
window.addEventListener('click', function (e) { if (e.target.closest && e.target.closest('a')) e.preventDefault(); }, true);
window.addEventListener('load', function () { setTimeout(async function () {
  var out = [], seen = {}, states = 0, seed = 7;
  function wait() { return new Promise(function (r) { setTimeout(r, 40); }); }
  function rnd(n) { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return Math.floor(seed / 65536) % n; }
  function box(e) { return e.getBoundingClientRect(); }
  function gone(e) { for (var x = e; x && x.nodeType === 1; x = x.parentElement) { var c = getComputedStyle(x); if (c.display === 'none' || c.visibility === 'hidden' || +c.opacity < 0.05) return true; } return false; }
  function look(w, state) {
    states++;
    function bad(kind, what) { var key = w.dataset.w + kind + what.replace(/[0-9.,−+-]+/g, '#'); if (!seen[key]) { seen[key] = 1; out.push([w.dataset.w, state, kind, what]); } }
    w.querySelectorAll('.readout').forEach(function (r) {
      if (gone(r)) return;
      var R = box(r); r.querySelectorAll('b,small').forEach(function (b) {
        var g = document.createRange(); g.selectNodeContents(b); var B = g.getBoundingClientRect();
        if (B.width && (B.right > R.right - 1 || B.left < R.left)) bad('撑出格子', b.textContent);
      });
    });
    w.querySelectorAll('svg').forEach(function (s) {
      if (s.parentElement.closest('svg') || gone(s)) return;
      var S = box(s), t = [].slice.call(s.querySelectorAll('text')).filter(function (x) { return x.textContent.trim() && !x.closest('defs,[clip-path],svg svg') && !gone(x); });
      if (!S.width || t.length > 260) return;
      var B = t.map(box);
      t.forEach(function (x, i) { var b = B[i]; if (b.width && (b.left < S.left - 2 || b.right > S.right + 2 || b.top < S.top - 2 || b.bottom > S.bottom + 2)) bad('文字出界', x.textContent); });
      for (var i = 0; i < t.length; i++) for (var j = i + 1; j < t.length; j++) {
        var a = B[i], c = B[j], dx = Math.min(a.right, c.right) - Math.max(a.left, c.left), dy = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
        if (dx > 2.5 && dy > 4 && dx * dy > 0.15 * Math.min(a.width * a.height, c.width * c.height)) bad('文字相叠', t[i].textContent + ' × ' + t[j].textContent);
      }
    });
    var W = box(w); w.querySelectorAll('svg,.wrow,.wnote,table').forEach(function (x) { if (gone(x)) return; var b = box(x); if (b.width && b.right > W.right + 2 && !x.closest('.wscroll,.tbl') && getComputedStyle(x.parentElement).overflowX === 'visible') bad('比部件宽', x.tagName); });
  }
  function fire(e) { e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); }
  function name(e) { return (e.getAttribute('aria-label') || (e.closest('label') || {}).textContent || e.type || e.tagName).trim().slice(0, 14); }
  document.querySelectorAll('details').forEach(function (d) { d.open = true; });
  var ws = [].slice.call(document.querySelectorAll('.widget[data-w]')).filter(function (w) { return !w.hidden; });
  for (var k = 0; k < ws.length; k++) {
    var w = ws[k], n = Math.min(24, w.querySelectorAll('button').length), i, b;
    look(w, '一开始');
    for (i = 0; i < n; i++) { b = w.querySelectorAll('button')[i]; if (!b || b.disabled) continue; try { b.click(); } catch (x) { } await wait(); look(w, '按了“' + b.textContent.trim().slice(0, 12) + '”'); }
    var sel = w.querySelectorAll('select');
    for (i = 0; i < sel.length; i++) for (var o = 0; o < Math.min(12, sel[i].options.length); o++) { sel[i].selectedIndex = o; try { fire(sel[i]); } catch (x) { } await wait(); look(w, '选了“' + sel[i].options[o].textContent.trim().slice(0, 14) + '”'); }
    var r = [].slice.call(w.querySelectorAll('input[type=range]')).filter(function (e) { return !e.disabled; }), all = Math.pow(3, r.length), turns = Math.min(all, 81);
    for (i = 0; i < turns; i++) {
      var state = [], c = all <= 81 ? i : rnd(all);
      r.forEach(function (e) {
        var lo = +e.min || 0, hi = e.max === '' ? 100 : +e.max, f = (c % 3) / 2; c = Math.floor(c / 3); e.value = lo + f * (hi - lo);
        try { fire(e); } catch (x) { } state.push(name(e) + '=' + e.value);
      });
      if (!r.length) break;
      await wait(); look(w, state.join('，'));
    }
  }
  var p = document.createElement('pre'); p.id = 'corner-out'; p.textContent = JSON.stringify({ out: out, states: states, widgets: ws.length }); document.body.appendChild(p);
}, 500); });
</script>
"""
NARROW = "<style>.readout{max-width:44px;overflow:visible}</style>"


def main(argv: list[str]) -> int:
    try:
        from qa import page_file
        from shot import chrome
        browser = chrome()
    except (ImportError, SystemExit) as e:
        print(f"跳过  没有找到 Chrome（{e}）")
        return 0
    names = [a for a in argv if not a.startswith("-")] or sorted(p.stem for p in (ROOT / "build" / "pages").glob("*.json"))
    bad = states = widgets = 0
    for name in names:
        src = page_file(name)
        text = src.read_text(encoding="utf-8")
        if 'class="widget" data-w=' not in text:
            continue
        tmp = src.with_name(f".corner-{src.name}")
        tmp.write_text(text.replace("<head>", "<head>" + LOOK, 1).replace("</head>", (NARROW if "--break" in argv else "") + "</head>", 1), encoding="utf-8")
        try:
            with tempfile.TemporaryDirectory() as profile:
                r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}", "--window-size=1440,1200", "--virtual-time-budget=120000",
                                    "--dump-dom", tmp.resolve().as_uri()], capture_output=True, text=True, timeout=600)
        except subprocess.TimeoutExpired:
            r = None
        finally:
            tmp.unlink(missing_ok=True)
        m = re.search(r'<pre id="corner-out">(.*?)</pre>', r.stdout, re.S) if r else None
        if not m:
            bad += 1
            print(f"FAIL  {name}：没有跑完")
            continue
        d = json.loads(html.unescape(m.group(1)))
        states += d["states"]
        widgets += d["widgets"]
        for w, state, kind, what in d["out"]:
            bad += 1
            print(f"FAIL  {name}/{w}：{kind}　{what[:90]}\n        {state[:150]}", flush=True)
    print(f"{'FAIL' if bad else 'PASS'}  拧到头测试：{widgets} 个部件，{states} 种状态，{bad} 种不对")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
