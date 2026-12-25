/* cache 实验台：给一串地址，一步一步看它怎样拆成 tag / index / offset、命中还是 miss、换掉了谁、脏行什么时候写回。
   参数：mode=read（只有读，cache1 用）或 write（带写策略，cache2 用）；seq=预置名；size ways line 初始形状。
   算法在 model 里，和 labs/cache1/cachesim.py 是同一个（LRU），miss 的分类也一样；写回次数和一份独立的 Python 模型对过。 */
window.LAB_WIDGETS.cachelab = function (el, args) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.cachelab.model;
  var write = args.mode === 'write';
  var cfg = { size: +args.size || 128, line: +args.line || 16, ways: +args.ways || 1, back: true };
  var PRE = write ? M.WRITE_PRESETS : M.READ_PRESETS;
  var text = (PRE[args.seq] || PRE[Object.keys(PRE)[0]]).s, ops, st, pos, last;

  function hex(v, n) { return '0x' + (v < 0 ? 0 : v).toString(16).padStart(n || 3, '0'); }
  function seg(label, opts, get, set) {
    var s = h('span', { class: 'seg', role: 'group', 'aria-label': label });
    opts.forEach(function (o) {
      s.appendChild(h('button', { type: 'button', text: o[1], 'data-v': o[0], onclick: function () { set(o[0]); restart(); } }));
    });
    s.paint = function () { Array.prototype.forEach.call(s.children, function (b) { b.className = String(get()) === b.getAttribute('data-v') ? 'on' : ''; }); };
    return h('label', {}, [label, s]);
  }
  var segs = [];
  function addSeg(label, opts, get, set) { var l = seg(label, opts, get, set); segs.push(l.lastChild); return l; }
  var row1 = h('div', { class: 'wrow' }, [
    addSeg('容量', [[64, '64 B'], [128, '128 B'], [256, '256 B']], function () { return cfg.size; }, function (v) { cfg.size = +v; }),
    addSeg('一行', [[8, '8 B'], [16, '16 B'], [32, '32 B']], function () { return cfg.line; }, function (v) { cfg.line = +v; }),
    addSeg('相联度', [[1, '直接映射'], [2, '2 路'], [4, '4 路'], [0, '全相联']], function () { return cfg.ways === cfg.size / cfg.line && cfg.ways > 4 ? 0 : cfg.ways; },
      function (v) { cfg.ways = +v === 0 ? cfg.size / cfg.line : +v; })
  ]);
  if (write) row1.appendChild(addSeg('写', [[1, '写回'], [0, '写穿']], function () { return cfg.back ? 1 : 0; }, function (v) { cfg.back = +v === 1; }));

  var input = h('input', { type: 'text', spellcheck: 'false', style: 'flex:1;min-width:300px', 'aria-label': '地址序列' });
  input.addEventListener('change', function () { text = input.value; restart(); });
  input.addEventListener('keydown', function (e) { if (e.key === 'Enter') { text = input.value; restart(); } });
  var pres = h('span', { class: 'wrow', style: 'margin:0;gap:6px' });
  Object.keys(PRE).forEach(function (k) { pres.appendChild(h('button', { type: 'button', class: 'b', text: PRE[k].n, onclick: function () { text = PRE[k].s; restart(); } })); });
  var bStep = h('button', { type: 'button', class: 'b primary', text: '走一步 →', onclick: function () { step(); paint(); } });
  var bAll = h('button', { type: 'button', class: 'b', text: '全部走完', onclick: function () { while (pos < ops.length) step(); paint(); } });
  var bAgain = h('button', { type: 'button', class: 'b', text: '从头来', onclick: restart });

  var addr = h('div', { class: 'cl-addr' }), grid = h('div', { class: 'cl-grid' }), note = h('div', { class: 'wnote', 'aria-live': 'polite' });
  var reads = h('div', { class: 'readouts' }), log = h('div', { class: 'cl-log', 'aria-label': '走过的每一步' });
  el.appendChild(h('style', { text: '.cl-addr{margin:12px 0 6px;overflow-x:auto}.cl-bits{display:inline-flex;gap:14px;align-items:flex-end}.cl-f{text-align:center}'
    + '.cl-f .b{font:700 17px var(--mono);letter-spacing:1px;padding:4px 8px;border-radius:7px;border:1.5px solid;display:block}'
    + '.cl-f small{font-size:12px;color:var(--ink3);display:block;margin-top:3px}.cl-tag .b{color:var(--ctl);background:var(--ctl-bg);border-color:var(--ctl)}'
    + '.cl-idx .b{color:var(--comb);background:var(--comb-bg);border-color:var(--comb)}.cl-off .b{color:var(--io);background:var(--io-bg);border-color:var(--io)}'
    + '.cl-grid{display:grid;gap:5px;margin:10px 0;overflow-x:auto}.cl-set{display:flex;gap:6px;align-items:stretch}.cl-set>i{flex:0 0 46px;font:600 12.5px var(--mono);font-style:normal;color:var(--ink3);align-self:center;text-align:right;padding-right:4px}'
    + '.cl-set.cur>i{color:var(--comb)}.cl-way{flex:1 1 0;min-width:118px;border:1.5px solid var(--line);border-radius:8px;padding:4px 9px;background:var(--paper2);min-height:44px;font-size:12.5px;color:var(--ink3)}'
    + '.cl-way b{font:700 13.5px var(--mono);color:var(--ink)}.cl-way em{font-style:normal;color:var(--seq);font-weight:700;margin-left:6px}'
    + '.cl-way.hit{border-color:var(--mem);background:var(--mem-bg)}.cl-way.fill{border-color:var(--gold);background:var(--gold-bg)}'
    + '.cl-log{display:flex;flex-wrap:wrap;gap:4px;margin-top:8px}.cl-log span{font:600 12px var(--mono);padding:2px 6px;border-radius:5px;border:1px solid}'
    + '.cl-log .h{color:var(--mem);border-color:var(--mem);background:var(--mem-bg)}.cl-log .m{color:var(--hot);border-color:var(--hot);background:var(--hot-bg)}'
    + '.cl-log .n{color:var(--ink3);border-color:var(--line)}' }));
  el.appendChild(row1);
  el.appendChild(h('div', { class: 'wrow' }, [h('label', { style: 'flex:1' }, ['地址', input]), bStep, bAll, bAgain]));
  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '现成的几串：' }), pres]));
  el.appendChild(addr); el.appendChild(grid); el.appendChild(note); el.appendChild(reads); el.appendChild(log);

  function restart() {
    if (cfg.ways > cfg.size / cfg.line) cfg.ways = cfg.size / cfg.line;
    var p = M.parse(text);
    ops = p.ops; st = M.init(cfg); pos = 0; last = null;
    input.value = text;
    input.style.borderColor = p.bad.length ? 'var(--hot)' : '';
    paint();
    if (p.bad.length) note.textContent = '看不懂“' + p.bad[0] + '”。地址写成 0x40 这样的十六进制数' + (write ? '，写操作前面加一个 w，例如 w0x44' : '') + '，用空格隔开。';
  }
  function step() { if (pos < ops.length) { last = M.step(st, ops[pos]); last.op = ops[pos]; pos++; } }
  function range(block) { var a = block * cfg.line; return hex(a) + ' – ' + hex(a + cfg.line - 1); }
  function paint() {
    segs.forEach(function (s) { s.paint(); });
    bStep.disabled = bAll.disabled = pos >= ops.length;
    var sets = cfg.size / cfg.line / cfg.ways, cur = last ? last.op : ops[0];
    /* 地址拆成三段 */
    addr.textContent = '';
    if (cur) {
      var w = Math.max(10, M.bits(Math.max.apply(null, ops.map(function (o) { return o.a; })))), ob = Math.log2(cfg.line), ib = Math.log2(sets), b = cur.a.toString(2).padStart(w, '0');
      var parts = [['tag', '标记 tag', b.slice(0, w - ib - ob), cur.a >> (ib + ob)], ['idx', '组号 index', b.slice(w - ib - ob, w - ob), (cur.a >> ob) % sets], ['off', '行内 offset', b.slice(w - ob), cur.a % cfg.line]];
      var bits = h('div', { class: 'cl-bits' }, [h('div', { class: 'cl-f' }, [h('span', { class: 'b', style: 'border-color:transparent', text: (cur.w ? 'w ' : '') + hex(cur.a) + ' =' }), h('small', { text: last ? '刚才这一步' : '第一个' })])]);
      parts.forEach(function (p) {
        if (!p[2]) return;
        bits.appendChild(h('div', { class: 'cl-f cl-' + p[0] }, [h('span', { class: 'b', text: p[2] }), h('small', { text: p[1] + ' = ' + p[3] })]));
      });
      addr.appendChild(bits);
    }
    /* 每组每路里是什么；LRU 的次序写成“最久没用”那个 */
    grid.textContent = '';
    for (var s = 0; s < sets; s++) {
      var r = h('div', { class: 'cl-set' + (last && last.set === s ? ' cur' : '') }, [h('i', { text: sets === 1 ? '唯一' : '组 ' + s })]);
      for (var k = 0; k < cfg.ways; k++) {
        var c = st.sets[s][k], box = h('div', { class: 'cl-way' + (last && last.set === s && last.way === k ? (last.hit ? ' hit' : ' fill') : '') });
        if (c) {
          box.appendChild(h('div', {}, [h('b', { text: 'tag ' + c.tag }), c.dirty ? h('em', { text: '脏' }) : null]));
          box.appendChild(h('div', { text: range(c.block) }));
        } else box.appendChild(h('div', { style: 'line-height:34px', text: '空' }));
        r.appendChild(box);
      }
      grid.appendChild(r);
    }
    if (last) note.textContent = M.explain(last, cfg, hex, range);
    else if (ops.length) note.textContent = '先在心里走一步：' + (ops[0].w ? '写 ' : '读 ') + hex(ops[0].a) + ' 会放到哪里？命中还是 miss？再点“走一步”。';
    var x = st.stats, all = x.hit + x.miss;
    reads.textContent = '';
    [['访问', String(all)], ['命中', String(x.hit) + (all ? '（' + Math.round(100 * x.hit / all) + '%）' : '')],
      ['miss：冷 / 容量 / 冲突', x.miss ? x.cold + ' / ' + x.capacity + ' / ' + x.conflict + (x.nowa ? '，写 miss 不取 ' + x.nowa : '') : '0'],
      ['从存储器取', x.fetched + ' 字节']].concat(write ? [['写到存储器', x.written + ' 字节' + (cfg.back ? '（写回 ' + x.wb + ' 行）' : '')]] : [])
      .forEach(function (p) { reads.appendChild(h('div', { class: 'readout' }, [h('small', { text: p[0] }), h('b', { text: p[1], style: 'font-size:16px' })])); });
    log.textContent = '';
    ops.forEach(function (o, i) {
      var done = i < pos, res = done ? st.trace[i] : null;
      log.appendChild(h('span', { class: !done ? 'n' : res.hit ? 'h' : 'm', title: done ? (res.hit ? '命中' : 'miss') : '还没走到', text: (o.w ? 'w' : '') + hex(o.a).slice(2) }));
    });
  }
  restart();
};
window.LAB_WIDGETS.cachelab.model = {
  READ_PRESETS: {
    walk: { n: '顺着走两行', s: '0x100 0x104 0x108 0x10c 0x110 0x114 0x118 0x11c 0x100 0x104' },
    clash: { n: '两处来回跳', s: '0x040 0x140 0x044 0x144 0x048 0x148 0x04c 0x14c' },
    three: { n: '三处来回跳', s: '0x040 0x140 0x240 0x044 0x144 0x244 0x048 0x148 0x248' },
    loop: { n: '比 cache 大一点的循环', s: '0x000 0x010 0x020 0x030 0x040 0x050 0x060 0x070 0x080 0x000 0x010 0x020 0x030 0x040 0x050 0x060 0x070 0x080' }
  },
  WRITE_PRESETS: {
    rw: { n: '写了再换走', s: 'w0x040 0x044 0x140 0x040' },
    count: { n: '循环里改一个变量', s: '0x080 w0x080 0x100 0x080 w0x080 0x110 0x080 w0x080 0x120 0x080 w0x080' },
    copy: { n: '抄一段内存', s: '0x000 w0x100 0x004 w0x104 0x008 w0x108 0x00c w0x10c 0x010 w0x110 0x014 w0x114 0x018 w0x118 0x01c w0x11c' },
    fill: { n: '清零一片内存', s: 'w0x100 w0x104 w0x108 w0x10c w0x110 w0x114 w0x118 w0x11c w0x120 w0x124 w0x128 w0x12c' }
  },
  bits: function (v) { return v < 1 ? 1 : v.toString(2).length; },
  parse: function (text) {
    var ops = [], bad = [];
    String(text).trim().split(/[\s,，]+/).forEach(function (t) {
      var m = /^([rRwW]?)(?:0x)?([0-9a-fA-F]{1,5})$/.exec(t);
      if (m) ops.push({ w: /w/i.test(m[1]), a: parseInt(m[2], 16) });
      else if (t) bad.push(t);
    });
    return { ops: ops.slice(0, 200), bad: bad };
  },
  init: function (cfg) {
    var n = cfg.size / cfg.line / cfg.ways, sets = [];
    for (var i = 0; i < n; i++) sets.push(new Array(cfg.ways).fill(null));
    return { cfg: cfg, sets: sets, clock: 0, seen: {}, full: [], trace: [],
      stats: { hit: 0, miss: 0, cold: 0, capacity: 0, conflict: 0, nowa: 0, fetched: 0, written: 0, wb: 0 } };
  },
  /* 一次访问。返回命中没有、放在哪一路、换掉了谁、miss 是哪一种 */
  step: function (st, op) {
    var c = st.cfg, block = Math.floor(op.a / c.line), n = st.sets.length, s = block % n, tag = Math.floor(block / n), set = st.sets[s], x = st.stats;
    var way = set.findIndex(function (e) { return e && e.tag === tag; }), out = { set: s, tag: tag, block: block, hit: way >= 0, evicted: null, stored: true };
    st.clock++;
    /* 参照的全相联 cache：st.full 里最后一个是最近用的 */
    var inFull = st.full.indexOf(block);
    if (out.hit) x.hit++;
    else {
      x.miss++;
      /* 写穿、不分配：写 miss 直接去存储器，这一行根本没有取进来，不属于那三种原因 */
      if (op.w && !c.back) { out.stored = false; out.kind = 'nowa'; way = -1; }
      else out.kind = !st.seen[block] ? 'cold' : inFull < 0 ? 'capacity' : 'conflict';
      x[out.kind]++;
      if (!out.stored) { /* 什么都不放 */ }
      else {
        way = set.indexOf(null);
        if (way < 0) set.forEach(function (e, i) { if (way < 0 || e.used < set[way].used) way = i; });
        if (set[way]) {
          out.evicted = set[way];
          if (set[way].dirty) { x.wb++; x.written += c.line; }
        }
        set[way] = { tag: tag, block: block, dirty: false, used: 0 };
        x.fetched += c.line;
      }
    }
    if (way >= 0) set[way].used = st.clock;
    if (op.w) { if (c.back) set[way].dirty = true; else x.written += 4; }
    if (inFull >= 0) st.full.splice(inFull, 1);
    if (!(op.w && !c.back && inFull < 0)) st.full.push(block);
    if (st.full.length > c.size / c.line) st.full.shift();
    if (out.stored) st.seen[block] = true;
    out.way = way; out.w = op.w;
    st.trace.push(out);
    return out;
  },
  explain: function (r, cfg, hex, range) {
    var KIND = { cold: '第一次碰到这一行，再大的 cache 也躲不掉（冷 miss）', capacity: '同样大的全相联 cache 里也已经被挤掉了：容量不够', conflict: '同样大的全相联 cache 里还在：是几行抢同一组（冲突）' };
    var where = '行 ' + range(r.block) + '，应当在' + (cfg.ways === cfg.size / cfg.line ? '任意一格' : '第 ' + r.set + ' 组') + '，tag ' + r.tag + '。';
    if (r.hit) return (r.w ? '写' : '读') + ' ' + hex(r.op.a) + '：' + where + '找到了，命中。' + (r.w ? (cfg.back ? '只改 cache，这一行标成脏的，存储器里还是旧值。' : '改 cache，同时写进存储器。') : '');
    if (!r.stored) return '写 ' + hex(r.op.a) + '：' + where + '没有找到，miss。写穿、不分配：直接写进存储器，不取这一行，所以它也不属于冷、容量、冲突。';
    var s = (r.w ? '写' : '读') + ' ' + hex(r.op.a) + '：' + where + '没有找到，miss。' + KIND[r.kind] + '。';

    if (r.evicted) s += '换掉最久没用的 ' + range(r.evicted.block) + (r.evicted.dirty ? '；它是脏的，先把整行写回存储器。' : '；它和存储器里一样，直接丢掉。');
    return s + '取回 ' + range(r.block) + (r.w ? '，再把要写的改进去，标成脏的。' : '。');
  }
};
