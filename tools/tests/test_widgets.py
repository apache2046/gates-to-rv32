#!/usr/bin/env python3
"""乱按测试：把网页里每一个交互部件随机操作一百多次，看它报不报错，会不会冒出 NaN、undefined 之类的东西。

    python3 -B test_widgets.py                 全部已经生成的页面
    python3 -B test_widgets.py cache1 pipe2    只试这几页
    python3 -B test_widgets.py --seed 7        换一组随机操作

它不知道答案对不对（那要靠各章自己的核对），只保证怎么按都不会坏。需要 Chrome 或 Chromium；没有就跳过。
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

MONKEY = r"""
<script>
var __err = [];
window.addEventListener('error', function (e) { __err.push(e.message + ' @' + e.lineno); });
window.addEventListener('unhandledrejection', function (e) { __err.push('promise: ' + e.reason); });
window.alert = window.print = function () {}; window.confirm = function () { return true; }; window.prompt = function () { return '12'; }; window.open = function () { return null; };
window.addEventListener('click', function (e) { if (e.target.closest && e.target.closest('a')) e.preventDefault(); }, true);      // 不许跳到别的页面去
window.addEventListener('load', function () { setTimeout(function () {
  var seed = SEED, out = [];
  function rnd(n) { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return Math.floor(seed / 65536) % n; }
  var WORDS = ['0', '1', '7', '255', '-1', '-128', '65536', '4294967295', '0xff', '1010', 'abc', '', ' ', '3.75', '1e9', 'x5', '999999999999'];
  function fire(e, type) { e.dispatchEvent(new Event(type, { bubbles: true })); }
  function act(e) {
    var tag = e.tagName;
    if (tag === 'SELECT') { if (e.options.length) { e.selectedIndex = rnd(e.options.length); fire(e, 'input'); fire(e, 'change'); } return 'select'; }
    if (tag === 'TEXTAREA') { e.value = WORDS[rnd(WORDS.length)]; fire(e, 'input'); fire(e, 'change'); return 'text'; }
    if (tag === 'INPUT') {
      var t = (e.type || 'text').toLowerCase();
      if (t === 'checkbox' || t === 'radio' || t === 'button') { e.click(); return t; }
      if (t === 'range') { var lo = +e.min || 0, hi = e.max === '' ? 100 : +e.max, st = +e.step || 1; e.value = lo + st * rnd(Math.floor((hi - lo) / st) + 1); }
      else e.value = WORDS[rnd(WORDS.length)];
      fire(e, 'input'); fire(e, 'change');
      if (rnd(2)) e.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
      return t;
    }
    if (e.dispatchEvent && e.namespaceURI && e.namespaceURI.indexOf('svg') >= 0) { e.dispatchEvent(new MouseEvent('click', { bubbles: true })); return 'svg'; }
    if (rnd(12) === 0) { e.dispatchEvent(new KeyboardEvent('keydown', { key: ['Enter', ' ', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Escape'][rnd(7)], bubbles: true })); return 'key'; }
    e.click(); return 'click';
  }
  document.querySelectorAll('details').forEach(function (d) { d.open = true; });
  document.querySelectorAll('.widget[data-w]').forEach(function (w) {
    var RE = /NaN|undefined|\[object |Infinity|null/g, n0 = __err.length, k = 0, log = [], scope = w.hidden ? document.querySelector('main') : w;      // 藏起来的部件管着整页的小计算器
    var before = (scope.innerText || '').match(RE) || [], links = scope.querySelectorAll('a,[role=link]').length;
    for (; k < 150; k++) {
      var ctl = [].filter.call(scope.querySelectorAll('button,input,select,textarea,[role=button],[tabindex]'), function (e) { return !e.disabled && !e.closest('a,[role=link]'); });
      if (!ctl.length) break;
      var e = ctl[rnd(ctl.length)], what = '';
      try { what = act(e); } catch (x) { __err.push('throw: ' + x.message); }
      if (__err.length > n0 && !log.length) log.push('第 ' + (k + 1) + ' 步 ' + what + ' ' + (e.textContent || e.value || e.className.baseVal || '').trim().slice(0, 30));
    }
    var txt = scope.innerText || '', bad = (txt.match(RE) || []).filter(function (x) { return before.indexOf(x) < 0; });
    out.push({ w: w.dataset.w, acts: k, links: links, errs: __err.slice(n0, n0 + 2).concat(log), bad: bad.slice(0, 2), blank: txt.trim().length < 5 && !scope.querySelector('svg,canvas') });
  });
  var p = document.createElement('pre'); p.id = 'monkey-out'; p.textContent = JSON.stringify({ out: out, early: __err.slice(0, 2) }); document.body.appendChild(p);
}, 500); });
</script>
"""


MAY_SHOW = {"fp32lab": {"NaN", "Infinity"}, "handlebox": {"null"}}      # 这几个部件里，这些字本来就是内容


def main(argv: list[str]) -> int:
    try:
        from qa import page_file
        from shot import chrome
        browser = chrome()
    except (ImportError, SystemExit) as e:
        print(f"跳过  没有找到 Chrome（{e}）")
        return 0
    seed = argv[argv.index("--seed") + 1] if "--seed" in argv else "1"
    names = [a for i, a in enumerate(argv) if not a.startswith("-") and (i == 0 or argv[i - 1] != "--seed")]
    names = names or sorted(p.stem for p in (ROOT / "build" / "pages").glob("*.json"))
    bad = total = acts = 0
    for name in names:
        src = page_file(name)
        text = src.read_text(encoding="utf-8")
        if 'class="widget" data-w=' not in text:
            continue
        tmp = src.with_name(f".monkey-{src.name}")
        tmp.write_text(text.replace("<head>", "<head>" + MONKEY.replace("SEED", seed), 1), encoding="utf-8")
        try:
            with tempfile.TemporaryDirectory() as profile:
                r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}", "--window-size=1440,1200", "--virtual-time-budget=20000",
                                    "--dump-dom", tmp.resolve().as_uri()], capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            r = None
        finally:
            tmp.unlink(missing_ok=True)
        m = re.search(r'<pre id="monkey-out">(.*?)</pre>', r.stdout, re.S) if r else None
        if not m:
            bad += 1
            print(f"FAIL  {name}：没有跑完，多半是某个部件进了死循环")
            continue
        for w in json.loads(html.unescape(m.group(1)))["out"]:
            total += 1
            acts += w["acts"]
            what = w["errs"] + [f"页面上出现 {b}" for b in w["bad"] if b not in MAY_SHOW.get(w["w"], ())] + (["部件是空的"] if w["blank"] else []) + (["没有可以操作的东西"] if not w["acts"] and not w["links"] else [])
            if what:
                bad += 1
                print(f"FAIL  {name}/{w['w']}：" + "；".join(str(x)[:140] for x in what))
    print(f"{'FAIL' if bad else 'PASS'}  乱按测试：{total} 个部件，{acts} 次操作，{bad} 处不对")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
