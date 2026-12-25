/* 两个核、各一个会听总线的 cache，盯着同一行（里面有 x、y 两个字）。点一次读写，看两边的状态和总线。
   参数：mesi=0|1 一开始用哪种协议；seq=预置名。规则和 labs/cache2/snoop_cache.sv 相同，多了“换走”。
   算法在 model 里，和参考答案 labs/cache2/sol/mesi.py 搭起来的 Python 模型对过。 */
window.LAB_WIDGETS.msilab = function (el, args) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.msilab.model;
  var mesi = args.mesi === '1', st, queue, pos, last, count;
  var NAME = { I: '没有', S: '有，别人可能也有', E: '只有我有，没改过', M: '只有我有，改过了' };
  var ROLE = { I: 'io', S: 'mem', E: 'comb', M: 'hot' };

  var seg = h('span', { class: 'seg', role: 'group', 'aria-label': '协议' });
  [[0, 'MSI'], [1, 'MESI']].forEach(function (o) {
    seg.appendChild(h('button', { type: 'button', text: o[1], onclick: function () { mesi = !!o[0]; restart(queue); } }));
  });
  var pres = h('span', { class: 'wrow', style: 'margin:0;gap:6px' });
  Object.keys(M.PRESETS).forEach(function (k) {
    pres.appendChild(h('button', { type: 'button', class: 'b', text: M.PRESETS[k].n, onclick: function () { restart(M.parse(M.PRESETS[k].s)); } }));
  });
  var bStep = h('button', { type: 'button', class: 'b primary', text: '走一步 →', onclick: function () { next(); paint(); } });
  var bAll = h('button', { type: 'button', class: 'b', text: '全部走完', onclick: function () { while (pos < queue.length) next(); paint(); } });
  var bAgain = h('button', { type: 'button', class: 'b', text: '从头来', onclick: function () { restart(queue); } });
  var board = h('div', { class: 'ml-board' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' }), reads = h('div', { class: 'readouts' }), log = h('div', { class: 'ml-log' });
  el.appendChild(h('style', { text: '.ml-board{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin:12px 0}.ml-box{border:1.5px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--paper2);text-align:center}'
    + '.ml-box h5{margin:0 0 6px;font-size:14px;color:var(--ink)}.ml-st{display:inline-block;font:800 26px var(--mono);border:2px solid;border-radius:9px;padding:2px 16px;margin:2px 0}'
    + '.ml-io{color:var(--io);border-color:var(--io);background:var(--io-bg)}.ml-mem{color:var(--mem);border-color:var(--mem);background:var(--mem-bg)}'
    + '.ml-comb{color:var(--comb);border-color:var(--comb);background:var(--comb-bg)}.ml-hot{color:var(--hot);border-color:var(--hot);background:var(--hot-bg)}'
    + '.ml-box p{margin:5px 0;font-size:12.5px;color:var(--ink3)}.ml-val{font:700 15px var(--mono);color:var(--ink)}.ml-btn{display:flex;flex-wrap:wrap;gap:5px;justify-content:center;margin-top:8px}'
    + '.ml-log{display:flex;flex-wrap:wrap;gap:4px;margin-top:8px}.ml-log span{font:600 12px var(--mono);padding:2px 6px;border-radius:5px;border:1px solid var(--line);color:var(--ink3)}'
    + '.ml-log .q{color:var(--mem);border-color:var(--mem);background:var(--mem-bg)}.ml-log .u{color:var(--hot);border-color:var(--hot);background:var(--hot-bg)}' }));
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['协议', seg]), bStep, bAll, bAgain]));
  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '现成的几串：' }), pres]));
  el.appendChild(board); el.appendChild(note); el.appendChild(reads); el.appendChild(log);

  function restart(q) { queue = q || []; pos = 0; last = null; count = 0; st = M.init(mesi); st.log = []; paint(); }
  function play(op) { count++; last = M.step(st, op, count); last.op = op; st.log.push({ op: op, used: !!last.bus }); }
  function next() { if (pos < queue.length) play(queue[pos++]); }
  function manual(op) { queue = queue.slice(0, pos).concat([op]); pos = queue.length; play(op); paint(); }
  function vals(c) { return 'x = ' + c.x + '　y = ' + c.y; }
  function core(k) {
    var c = st.c[k], b = h('div', { class: 'ml-btn' });
    [['读 x', 'r', 'x'], ['写 x', 'w', 'x'], ['读 y', 'r', 'y'], ['写 y', 'w', 'y'], ['换走', 'e', '']].forEach(function (o) {
      b.appendChild(h('button', { type: 'button', class: 'b', text: o[0], 'data-op': k + o[1] + o[2], onclick: function () { manual({ k: k, op: o[1], v: o[2] }); } }));
    });
    return h('div', { class: 'ml-box' }, [h('h5', { text: '核 ' + k + ' 的 cache' }), h('div', { class: 'ml-st ml-' + ROLE[c.s], text: c.s }), h('p', { text: NAME[c.s] }),
      h('div', { class: 'ml-val', text: c.s === 'I' ? '—' : vals(c) }), b]);
  }
  function paint() {
    Array.prototype.forEach.call(seg.children, function (b, i) { b.className = (i === 1) === mesi ? 'on' : ''; });
    bStep.disabled = bAll.disabled = pos >= queue.length;
    board.textContent = '';
    var stale = st.c[0].s === 'M' || st.c[1].s === 'M';
    board.appendChild(core(0));
    board.appendChild(h('div', { class: 'ml-box' }, [h('h5', { text: '总线' }), h('div', { class: 'ml-st ml-' + (last && last.bus ? 'hot' : 'io'), text: last && last.bus ? last.bus : '空闲' }),
      h('p', { text: last && last.bus ? M.BUS[last.bus] : '这一步没有用总线' }), h('h5', { text: '内存', style: 'margin-top:12px' }), h('div', { class: 'ml-val', text: vals(st.mem) }),
      h('p', { text: stale ? '旧的：新的在标着 M 的 cache 里' : '是新的' })]));
    board.appendChild(core(1));
    note.textContent = last ? M.explain(last) : '点两边的“读”“写”，或者选一串现成的，一步一步走。先猜：两边会变成什么状态？要不要用总线？';
    reads.textContent = '';
    [['读写', String(st.n) + ' 次'], ['用了总线', String(st.bus) + ' 次']].forEach(function (p) { reads.appendChild(h('div', { class: 'readout' }, [h('small', { text: p[0] }), h('b', { text: p[1], style: 'font-size:16px' })])); });
    log.textContent = '';
    st.log.forEach(function (o) { log.appendChild(h('span', { class: o.used ? 'u' : 'q', title: o.used ? '用了总线' : '没有用总线', text: M.show(o.op) })); });
    queue.slice(pos).forEach(function (o) { log.appendChild(h('span', { title: '还没走到', text: M.show(o) })); });
  }
  restart(M.parse((M.PRESETS[args.seq] || M.PRESETS.own).s));
};
window.LAB_WIDGETS.msilab.model = {
  PRESETS: {
    own: { n: '自己读了再写', s: '0rx 0wx 0rx 0wx' },
    both: { n: '两边都只读', s: '0rx 1rx 0rx 1rx 0rx 1rx' },
    turn: { n: '轮流写同一个 x', s: '0wx 1wx 0wx 1wx 0wx 1wx' },
    fake: { n: '一边写 x，一边写 y', s: '0wx 1wy 0wx 1wy 0wx 1wy' }
  },
  BUS: { RD: '读一行', RDX: '读一行，并请别人作废', UPG: '只请别人作废', WB: '把改过的行写回内存' },
  parse: function (s) { return s.split(' ').map(function (t) { return { k: +t[0], op: t[1], v: t[2] || '' }; }); },
  show: function (o) { return '核 ' + o.k + ({ r: ' 读 ', w: ' 写 ', e: ' 换走' })[o.op] + o.v; },
  init: function (mesi) { return { mesi: mesi, mem: { x: 0, y: 0 }, c: [{ s: 'I', x: 0, y: 0 }, { s: 'I', x: 0, y: 0 }], n: 0, bus: 0 }; },
  /* 一次访问。val 是要写的数。返回总线上发了什么、数据从哪里来、前后的状态、读到的数 */
  step: function (st, op, val) {
    var me = st.c[op.k], o = st.c[1 - op.k], out = { bus: null, from: null, before: [st.c[0].s, st.c[1].s], got: null, idle: false };
    function save(c) { st.mem.x = c.x; st.mem.y = c.y; }
    function fetch() {
      if (o.s === 'M') { save(o); out.from = 'other'; } else out.from = 'mem';
      me.x = st.mem.x; me.y = st.mem.y;
    }
    if (op.op === 'e') {
      if (me.s === 'M') { out.bus = 'WB'; save(me); }
      out.idle = me.s === 'I';
      me.s = 'I';
    } else {
      st.n++;
      if (op.op === 'r') {
        if (me.s === 'I') { out.bus = 'RD'; fetch(); me.s = st.mesi && o.s === 'I' ? 'E' : 'S'; if (o.s !== 'I') o.s = 'S'; }
        out.got = me[op.v];
      } else {
        if (me.s === 'I') { out.bus = 'RDX'; fetch(); o.s = 'I'; } else if (me.s === 'S') { out.bus = 'UPG'; o.s = 'I'; }
        me.s = 'M';
        me[op.v] = val; out.got = val;
      }
    }
    if (out.bus) st.bus++;
    out.after = [st.c[0].s, st.c[1].s];
    return out;
  },
  explain: function (r) {
    var k = r.op.k, o = 1 - k, was = r.before[k], s = '核 ' + k + ({ r: ' 读 ', w: ' 写 ', e: ' 换走这一行' })[r.op.op] + r.op.v + '：';
    if (r.op.op === 'e') return s + (r.idle ? '本来就没有。' : r.bus ? '改过，先写回内存，再丢掉。' : '没有改过，和内存一样，直接丢掉，总线都不用。');
    if (!r.bus) return s + (was === 'E' && r.op.op === 'w' ? '状态是 E，只有自己有：悄悄改成 M，不用告诉谁。' : '手上就有，状态是 ' + was + '，不用总线。');
    if (r.bus === 'UPG') return s + '手上有，但状态是 S，别人可能也有。发 UPG' + (r.before[o] !== 'I' ? '，核 ' + o + ' 把自己那份作废。' : '；其实核 ' + o + ' 并没有，白问了一次。');
    s += '手上没有，发 ' + r.bus + '。' + (r.from === 'other' ? '新的在核 ' + o + ' 手里（M），由它拿出来，同时写进内存。' : '内存里的就是新的，从内存拿。');
    if (r.bus === 'RDX') return s + (r.before[o] !== 'I' ? '核 ' + o + ' 把自己那份作废。' : '') + '改完是 M。';
    return s + (r.after[k] === 'E' ? '别人都没有，记成 E。' : r.before[o] === 'I' ? '记成 S。' : '两边都是 S。');
  }
};
