/* 你来当调度员：同一个时刻里，active 区的进程先跑哪个由读者点。换着次序多试几遍，看结果是不是总一样。 */
window.LAB_WIDGETS.simqueue = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.simqueue.model, scene, st, log, found, swept;

  el.appendChild(h('style', { text:
    '.sq-lanes{display:grid;grid-template-columns:minmax(0,2.5fr) minmax(0,1.5fr) minmax(0,1.25fr) minmax(0,1.25fr);gap:10px;margin:12px 0}' +
    '.sq-lane{border:1px solid var(--line);border-radius:10px;padding:8px 10px 10px;min-height:128px;background:var(--paper2)}.sq-lane.on{border-color:var(--accent);box-shadow:inset 0 3px 0 var(--accent)}' +
    '.sq-lane>b{display:block;font-size:13.5px;margin-bottom:6px}.sq-lane>b small{font-weight:500;color:var(--ink3);margin-left:6px}' +
    '.sq-chip,.widget button.sq-chip{display:block;width:100%;text-align:left;margin:6px 0 0;padding:6px 10px;border-radius:8px;border:1.4px solid var(--seq);background:var(--seq-bg);color:var(--ink);font:600 12.4px/1.55 var(--mono);white-space:pre-wrap;overflow-wrap:anywhere}' +
    '.widget button.sq-chip{cursor:pointer}.widget button.sq-chip:hover{outline:2px solid var(--seq)}.sq-chip.c,.widget button.sq-chip.c{border-color:var(--comb);background:var(--comb-bg)}.sq-chip.t,.widget button.sq-chip.t{border-color:var(--ctl);background:var(--ctl-bg)}' +
    '.sq-chip.n{border-color:var(--gold);background:var(--gold-bg)}.sq-chip.p{border-color:var(--io);background:var(--io-bg)}' +
    '.sq-two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;margin-top:12px}.sq-two h5{margin:0 0 4px;font-size:13.5px}.sq-log{margin:0;padding:0 0 0 1.5em;font-size:13.6px;line-height:1.7;min-height:7em}.sq-log code{font-size:12.6px}' +
    '.sq-res{font-size:13.8px;line-height:1.8}.sq-res .r{display:flex;gap:10px;flex-wrap:wrap;border-top:1px solid var(--line2);padding:3px 0}.sq-res .r b{font:700 13.2px/1.8 var(--mono)}.sq-res .r span{color:var(--ink3);font-size:12.8px}' +
    '@media (max-width:760px){.sq-lanes,.sq-two{grid-template-columns:minmax(0,1fr)}}' }));
  var tabs = h('span', { class: 'seg', role: 'group', 'aria-label': '选一段程序', style: 'flex-wrap:wrap' });
  M.scenes.forEach(function (s, i) { tabs.appendChild(h('button', { type: 'button', text: s.name, 'data-i': i, style: 'font-family:var(--font)', onclick: function () { load(i); } })); });
  var intro = h('p', { style: 'margin:10px 0 0;font-size:14.6px' }), lanes = h('div', { class: 'sq-lanes' }), vals = h('div', { class: 'wrow' }), logBox = h('ol', { class: 'sq-log', 'aria-live': 'polite' }), res = h('div', { class: 'sq-res' });
  var next = h('button', { type: 'button', class: 'b primary', onclick: advance }), again = h('button', { type: 'button', class: 'b', text: '回到这一刻的开头', onclick: restart });
  var all = h('button', { type: 'button', class: 'b', text: '把所有次序都走一遍', onclick: sweep });
  el.appendChild(h('div', { class: 'wrow' }, [tabs]));
  el.appendChild(intro); el.appendChild(vals); el.appendChild(lanes);
  el.appendChild(h('div', { class: 'wrow' }, [next, again, all]));
  el.appendChild(h('div', { class: 'sq-two' }, [h('div', null, [h('h5', { text: '刚才发生了什么' }), logBox]), h('div', null, [h('h5', { text: '试出来的结果' }), res])]));

  function load(i) {
    scene = M.scenes[i]; found = {}; swept = null;
    LAB.$$('button', tabs).forEach(function (b, k) { b.className = k === i ? 'on' : ''; b.setAttribute('aria-pressed', k === i); });
    intro.textContent = scene.intro;
    restart();
  }
  function restart() { st = M.start(scene); log = []; paint(); }
  function run(name) { log.push(M.run(scene, st, name)); after(); }
  function advance() { if (M.idle(st)) { restart(); return; } log.push(M.advance(scene, st)); after(); }
  function after() {
    if (M.idle(st)) { var k = M.outcome(scene, st); found[k] = found[k] || st.order.join(' → '); }
    paint();
  }
  function sweep() { swept = M.sweep(scene); paint(); }

  function lane(title, sub, on, kids, empty) {
    return h('div', { class: 'sq-lane' + (on ? ' on' : '') }, [h('b', null, [title, h('small', { text: sub })])].concat(kids.length ? kids : [h('div', { class: 'hint', text: empty })]));
  }
  function code(p) { return p.code.join('\n'); }
  function paint() {
    var idle = M.idle(st), stage = st.active.length ? 0 : st.inactive.length ? 1 : st.nba.length ? 2 : st.last.length ? 3 : -1;
    vals.innerHTML = '';
    scene.show.forEach(function (s) { vals.appendChild(h('label', null, [h('code', { text: s }), h('span', { class: 'vchip ' + (st.v[s] ? 'v1' : 'v0'), text: String(st.v[s]) })])); });
    if (scene.prints) vals.appendChild(h('label', null, ['屏幕上打印了', h('code', { text: st.out.length ? st.out.join('　') : '（还没有）' })]));
    lanes.innerHTML = '';
    lanes.appendChild(lane('active', st.active.length > 1 ? '点谁，谁先跑' : '点它，让它跑', stage === 0, st.active.map(function (n) {
      var p = scene.procs[n];
      return h('button', { type: 'button', class: 'sq-chip ' + p.kind, text: code(p), 'data-p': n, onclick: function () { run(n); } });
    }), '空了'));
    lanes.appendChild(lane('inactive', '等 #0 的', stage === 1, st.inactive.map(function (n) { return h('div', { class: 'sq-chip ' + scene.procs[n].kind, text: code(scene.procs[n]) }); }), '空'));
    lanes.appendChild(lane('NBA', '记下的写入', stage === 2, st.nba.map(function (w) { return h('div', { class: 'sq-chip n', text: w[0] + ' ← ' + w[1] }); }), '空'));
    lanes.appendChild(lane('postponed', '$strobe', stage === 3, st.last.map(function (s) { return h('div', { class: 'sq-chip p', text: '打印 ' + s }); }), '空'));
    next.textContent = idle ? '再来一次' : stage === 1 ? '搬 inactive 区的进程' : stage === 2 ? '做 NBA 区的写入' : stage === 3 ? '做 postponed 区' : 'active 区还有进程，先点它们';
    next.disabled = stage === 0;
    again.disabled = !log.length;
    logBox.innerHTML = '';
    log.forEach(function (t) { logBox.appendChild(h('li', { text: t })); });
    if (idle) logBox.appendChild(h('li', { text: '全空了：这一刻结束，时间可以往前走。', style: 'color:var(--ink3)' }));
    res.innerHTML = '';
    var keys = swept ? Object.keys(swept) : Object.keys(found);
    if (!keys.length) res.appendChild(h('div', { class: 'hint', text: '把这一刻走完，结果会记在这里。再换个次序走一遍，看是不是一样。' }));
    keys.sort().forEach(function (k) { res.appendChild(h('div', { class: 'r' }, [h('b', { text: k }), h('span', { text: swept ? swept[k].n + ' 种次序，例如 ' + swept[k].eg : found[k] })])); });
    if (swept) res.appendChild(h('div', { class: 'wnote', text: keys.length > 1 ? scene.verdict || '结果取决于先跑谁：这就是竞争。' : '怎么换次序都是这一个结果。' }));
    else if (keys.length > 1) res.appendChild(h('div', { class: 'wnote', text: scene.verdict || '已经出现 ' + keys.length + ' 种结果：这就是竞争。' }));
  }
  load(Math.max(0, M.scenes.findIndex(function (s) { return s.id === args.scene; })));
};

/* 一个只认同一时刻的小仿真器：active → inactive → NBA → postponed，规则和 minisim.py 的 run() 相同 */
window.LAB_WIDGETS.simqueue.model = (function () {
  var FF = 's', COMB = 'c', TB = 't';
  var scenes = [
    { id: 'nb', name: '两级移位，用 <=', show: ['d', 'q1', 'q2'], v: { d: 1, q1: 0, q2: 0 }, start: ['A', 'B'],
      intro: '时钟沿刚到，两个 always_ff 都被叫醒了。先跑哪一个，由你决定：在 active 区里点它。',
      procs: { A: { kind: FF, code: ['always_ff @(posedge clk)', '    q1 <= d;'], run: function (s) { s.nba('q1', s.v.d); } },
               B: { kind: FF, code: ['always_ff @(posedge clk)', '    q2 <= q1;'], run: function (s) { s.nba('q2', s.v.q1); } } } },
    { id: 'bl', name: '两级移位，用 =', show: ['d', 'q1', 'q2'], v: { d: 1, q1: 0, q2: 0 }, start: ['A', 'B'],
      intro: '只把 <= 换成了 =。两种次序各走一遍，比一比 q2。',
      procs: { A: { kind: FF, code: ['always_ff @(posedge clk)', '    q1 = d;'], run: function (s) { s.set('q1', s.v.d); } },
               B: { kind: FF, code: ['always_ff @(posedge clk)', '    q2 = q1;'], run: function (s) { s.set('q2', s.v.q1); } } } },
    { id: 'tb', name: '测试台在沿上改输入', show: ['en', 'q'], v: { en: 0, q: 0 }, start: ['A', 'B'],
      intro: '计数器在这个沿看 en，测试台也在这个沿把 en 从 0 改成 1。计数器这一次该不该加？',
      procs: { A: { kind: FF, code: ['always_ff @(posedge clk)', '    if (en) q <= q + 1;'], run: function (s) { if (s.v.en) s.nba('q', s.v.q + 1); else s.say('en 是 0，什么也不做'); } },
               B: { kind: TB, code: ['initial begin …', '    @(posedge clk) en = 1;'], run: function (s) { s.set('en', 1); } } } },
    { id: 'tbnb', name: '测试台改用 <=', show: ['en', 'q'], v: { en: 0, q: 0 }, start: ['A', 'B'],
      intro: '还是在沿上改，但用 <=：写入推迟到 NBA 区，那时计数器已经看过 en 了。',
      procs: { A: { kind: FF, code: ['always_ff @(posedge clk)', '    if (en) q <= q + 1;'], run: function (s) { if (s.v.en) s.nba('q', s.v.q + 1); else s.say('en 是 0，什么也不做'); } },
               B: { kind: TB, code: ['initial begin …', '    @(posedge clk) en <= 1;'], run: function (s) { s.nba('en', 1); } } } },
    { id: 'comb', name: '四段组合逻辑', show: ['ns', 'p', 'q', 'y'], v: { a: 1, b: 1, s: 0, ns: 0, p: 0, q: 1, y: 1 }, start: ['Q', 'N'],
      intro: 's 刚从 1 变成 0，读它的两段代码被叫醒了。输出 y 前后都该是 1，可是中途会不会掉到 0，要看次序。',
      procs: { Q: { kind: COMB, code: ['always_comb q  = b & s;'], sens: ['b', 's'], run: function (s) { s.set('q', s.v.b & s.v.s); } },
               N: { kind: COMB, code: ['always_comb ns = ~s;'], sens: ['s'], run: function (s) { s.set('ns', 1 - s.v.s); } },
               P: { kind: COMB, code: ['always_comb p  = a & ns;'], sens: ['a', 'ns'], run: function (s) { s.set('p', s.v.a & s.v.ns); } },
               Y: { kind: COMB, code: ['always_comb y  = p | q;'], sens: ['p', 'q'], run: function (s) { s.set('y', s.v.p | s.v.q); } } },
      extra: function (st) { return st.dipped ? '，中途掉到过 0' : '，一直是 1'; }, watch: 'y',
      verdict: '最后都是 1，只是中途的过程不同。组合逻辑不怕换次序，所以这不算竞争。' },
    { id: 'print', name: '三种打印', show: ['q'], v: { q: 7 }, start: ['A', 'B', 'C'], prints: true,
      intro: '同一个沿上，q 从 7 变成 8。三处打印各看到几？',
      procs: { A: { kind: FF, code: ['always_ff @(posedge clk)', '    q <= q + 1;'], run: function (s) { s.nba('q', s.v.q + 1); } },
               B: { kind: TB, code: ['always @(posedge clk) begin', '    $display(q);', '    $strobe(q);', 'end'], run: function (s) { s.print('$display', s.v.q); s.strobe('q'); } },
               C: { kind: TB, code: ['initial begin …', '    #0;', '    $display(q);'], run: function (s) { s.later('D'); } },
               D: { kind: TB, code: ['#0 之后接着跑', '$display(q);'], run: function (s) { s.print('#0 之后', s.v.q); } } } }
  ];
  function start(sc) {
    var v = {}, k;
    for (k in sc.v) v[k] = sc.v[k];
    return { v: v, active: sc.start.slice(), inactive: [], nba: [], last: [], out: [], order: [], dipped: false };
  }
  function idle(st) { return !st.active.length && !st.inactive.length && !st.nba.length && !st.last.length; }
  function api(sc, st, said) {
    var s = { v: st.v,
      set: function (n, x) {
        if (st.v[n] === x) { said.push(n + ' 本来就是 ' + x + '，没有变'); return; }
        st.v[n] = x;
        if (n === sc.watch && x === 0) st.dipped = true;
        var woke = Object.keys(sc.procs).filter(function (p) { return (sc.procs[p].sens || []).indexOf(n) >= 0 && st.active.indexOf(p) < 0; });
        st.active = st.active.concat(woke);
        said.push(n + ' 当场变成 ' + x + (woke.length ? '，叫醒读它的代码' : ''));
      },
      nba: function (n, x) { st.nba.push([n, x]); said.push('记下 ' + n + ' ← ' + x + '，先不写'); },
      print: function (who, x) { st.out.push(who + '：' + x); said.push('打印 ' + x); },
      strobe: function (n) { st.last.push(n); said.push('$strobe 排到最后'); },
      later: function (p) { st.inactive.push(p); said.push('遇到 #0，排进 inactive 区'); },
      say: function (t) { said.push(t); } };
    return s;
  }
  function run(sc, st, name) {
    var said = [], p = sc.procs[name];
    st.active.splice(st.active.indexOf(name), 1);
    st.order.push(label(p));
    p.run(api(sc, st, said));
    return '跑 ' + label(p) + '：' + said.join('；');
  }
  function label(p) { return p.code.length === 1 ? p.code[0].replace('always_comb ', '').replace(/ +/g, ' ').replace(/;$/, '') : p.code[1].trim().replace(/;$/, '').replace('@(posedge clk) ', ''); }
  function advance(sc, st) {
    var said = [], s = api(sc, st, said), todo;
    if (st.inactive.length) { st.active = st.inactive; st.inactive = []; return 'active 空了：把 inactive 区的进程搬过来'; }
    if (st.nba.length) { todo = st.nba; st.nba = []; todo.forEach(function (w) { s.set(w[0], w[1]); }); return 'NBA 区：' + said.join('；'); }
    todo = st.last; st.last = [];
    todo.forEach(function (n) { s.print('$strobe', st.v[n]); });
    return 'postponed 区：' + said.join('；');
  }
  function outcome(sc, st) {
    return sc.prints ? st.out.slice().sort().join('，') : (sc.watch ? [sc.watch] : sc.show).map(function (n) { return n + '=' + st.v[n]; }).join(' ') + (sc.extra ? sc.extra(st) : '');
  }
  /* 把 active 区的每一种选法都走到底 */
  function sweep(sc) {
    var found = {};
    (function go(st) {
      while (!st.active.length && !idle(st)) advance(sc, st);
      if (idle(st)) { var k = outcome(sc, st); if (!found[k]) found[k] = { n: 0, eg: st.order.join(' → ') }; found[k].n++; return; }
      st.active.forEach(function (name) { var c = JSON.parse(JSON.stringify(st)); run(sc, c, name); go(c); });
    })(start(sc));
    return found;
  }
  return { scenes: scenes, start: start, idle: idle, run: run, advance: advance, outcome: outcome, sweep: sweep };
})();
