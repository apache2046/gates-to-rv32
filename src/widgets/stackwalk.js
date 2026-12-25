/* 跟着栈走一遍：左边是正在执行的代码，中间是栈，右边是寄存器和调用关系。
   每一步的内容来自随课模拟器的真实执行记录（@gen isa_stackwalk 在构建时写进页面），这里只负责显示。 */
window.LAB_WIDGETS.stackwalk = function (el, args) {
  var h = LAB.h, M = window.LAB_WIDGETS.stackwalk.model;
  var progs = JSON.parse(document.getElementById('isa-stackwalk').textContent), cur = progs[0], k = 0;
  progs.forEach(function (p) { if (p.id === args.prog) cur = p; });
  var ROLE = ['data', 'seq', 'ctl', 'comb'];

  el.appendChild(h('style', { text:
    '.stw .g{display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,1.2fr) minmax(0,.86fr);gap:18px;align-items:start;margin-top:10px}' +
    '.stw .t{font-size:13px;font-weight:650;color:var(--ink2);margin-bottom:5px}.stw .cd{font:12.8px/1.62 var(--mono);border:1px solid var(--line);border-radius:9px;padding:7px 0;background:var(--code-bg);overflow-x:auto}' +
    '.stw .cd div{display:grid;grid-template-columns:18px 30px 52px 1fr;white-space:pre;padding:0 8px;min-width:max-content}.stw .cd i{font-style:normal;color:var(--ink3)}.stw .cd b{color:var(--p);font-weight:600}.stw .cd .now{background:var(--gold-bg)}.stw .cd .was{background:var(--paper2)}.stw .cd .now span{font-weight:700}' +
    '.stw .fn{margin-top:7px}.stw .sk div{display:grid;grid-template-columns:52px 1fr 34px;align-items:center;height:26px;font:12.8px var(--mono)}.stw .sk small{color:var(--ink3);font-size:11.5px}' +
    '.stw .sk span{height:24px;border-radius:4px;border:1.2px solid;display:flex;align-items:center;justify-content:space-between;padding:0 9px;font-weight:650}.stw .sk span b{font-weight:inherit}.stw .sk span.off{border-style:dashed;border-color:var(--line);color:var(--ink3);font-weight:400}' +
    '.stw .sk em{font-style:normal;color:var(--hot);font-weight:700;padding-left:5px;white-space:nowrap}.stw .sk .hit span{outline:2.5px solid var(--accent);outline-offset:1px}' +
    '.stw .own{font:600 12.5px var(--font);margin:7px 0 0 52px;display:flex;flex-wrap:wrap;gap:4px 12px}.stw .own i{width:12px;height:12px;border-radius:3px;display:inline-block;margin-right:5px;vertical-align:-1px;border:1.2px solid}' +
    '.stw .rg{border-collapse:collapse;font:12.8px var(--mono);width:100%}.stw .rg td{padding:3px 6px;border-top:1px solid var(--line2)}.stw .rg td:first-child{font-weight:700;width:3em}.stw .rg td:last-child{color:var(--ink3);text-align:right}.stw .rg .ch td{background:var(--gold-bg)}' +
    '.stw .cn{display:grid;gap:4px;justify-items:start;margin-top:14px}.stw .cn span{font:650 12.8px var(--mono);border:1.2px solid var(--io);border-radius:6px;padding:1px 9px;background:var(--io-bg)}' +
    '.stw .say{min-height:3.5em;margin:10px 0 0;padding:8px 14px;border-radius:9px;background:var(--accent-bg);font-size:14.8px}.stw input[type=range]{width:210px}.stw:focus-visible{outline-offset:6px}' +
    '@media (max-width:860px){.stw .g{grid-template-columns:minmax(0,1fr)}}' }));
  var root = h('div', { class: 'stw', tabindex: '0', 'aria-label': '栈的单步演示，左右方向键前后走' });
  el.appendChild(root);
  var seg = h('span', { class: 'seg', role: 'group', 'aria-label': '选一个程序', style: 'flex-wrap:wrap' });
  progs.forEach(function (p) { seg.appendChild(h('button', { type: 'button', 'data-p': p.id, text: p.title, style: 'font-family:var(--font)', onclick: function () { cur = p; k = 0; build(); } })); });
  function btn(text, fn, cls) { return h('button', { type: 'button', class: 'b' + (cls || ''), text: text, onclick: fn }); }
  var back = btn('◀ 上一条', function () { go(k - 1); }), fwd = btn('下一条 ▶', function () { go(k + 1); }, ' primary'), jump = btn('到下一次调用或返回', function () { go(M.nextEvent(cur, k)); });
  var bar = h('input', { type: 'range', min: '0', 'aria-label': '第几步', oninput: function () { go(+bar.value); } }), count = h('span', { class: 'hint' });
  var code = h('div', { class: 'cd' }), sk = h('div', { class: 'sk' }), own = h('div', { class: 'own' }), rg = h('table', { class: 'rg' }), cn = h('div', { class: 'cn' }), say = h('div', { class: 'say', 'aria-live': 'polite' });
  root.appendChild(h('div', { class: 'wrow' }, [seg]));
  root.appendChild(h('div', { class: 'wrow' }, [btn('从头', function () { go(0); }), back, fwd, jump, bar, count]));
  root.appendChild(say);
  root.appendChild(h('div', { class: 'g' }, [h('div', null, [h('div', { class: 't', text: '代码（左边是地址）' }), code]), h('div', null, [h('div', { class: 't', text: '栈（上面是高地址）' }), sk, own]),
    h('div', null, [h('div', { class: 't', text: '寄存器' }), rg, h('div', { class: 't', style: 'margin-top:14px', text: '谁调用了谁' }), cn])]));
  root.addEventListener('keydown', function (e) {
    if (e.target === bar || e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); go(k + 1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); go(k - 1); }
  });
  function hex(v, n) { var s = (v >>> 0).toString(16); while (s.length < n) s = '0' + s; return s; }

  function build() {
    LAB.$$('button', seg).forEach(function (b) { var on = b.getAttribute('data-p') === cur.id; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
    code.textContent = '';
    cur.src.forEach(function (l, i) { code.appendChild(h('div', { class: l[1] && i && !/^(back|more|done)/.test(l[1]) ? 'fn' : '' }, [h('i'), h('i', { text: hex(l[0], 2) }), h('b', { text: l[1] }), h('span', { text: l[2] })])); });
    bar.max = cur.steps.length;
    go(0);
  }
  function go(n) {
    k = Math.max(0, Math.min(cur.steps.length, n));
    var s = M.state(cur, k), last = k ? cur.steps[k - 1] : null;
    bar.value = k; count.textContent = '第 ' + k + ' / ' + cur.steps.length + ' 条';
    back.disabled = k === 0; fwd.disabled = jump.disabled = k === cur.steps.length;
    say.textContent = last ? last[1] : '按“下一条”开始。箭头指着的是马上要执行的那一行，这里会写出刚执行完的那条做了什么。';
    LAB.$$('div', code).forEach(function (d, i) {
      var now = i === s.next, was = last && i === last[0];
      d.classList.toggle('now', now); d.classList.toggle('was', !!was && !now); d.firstChild.textContent = now ? '▶' : '';
    });
    sk.textContent = '';
    sk.appendChild(h('div', null, [h('small', { text: '1000' }), h('small', { text: '栈顶' }), s.regs.sp === 0x1000 ? h('em', { text: '◀ sp' }) : h('i')]));
    for (var a = 0xFFC; a >= Math.min(cur.low, 0xFF0); a -= 4) {
      var f = M.owner(s, a), m = s.mem[a], role = f ? ROLE[f.depth % 4] : null;
      sk.appendChild(h('div', { class: last && last[3] && last[3][0] === a ? 'hit' : '' }, [h('small', { text: hex(a, 4) }),
        h('span', { class: role ? '' : 'off', style: role ? 'background:var(--' + role + '-bg);border-color:var(--' + role + ')' : '', title: role ? '归 ' + f.who + ' 用' : '在 sp 下面，不归任何人' },
          m ? [h('b', { text: m[1] }), h('b', { text: hex(m[0], 8) })] : [h('small', { text: role ? '没有用到' : '' })]), s.regs.sp === a ? h('em', { text: '◀ sp' }) : h('i')]));
    }
    own.textContent = '';
    s.frames.forEach(function (f) { var r = ROLE[f.depth % 4]; own.appendChild(h('span', null, [h('i', { style: 'background:var(--' + r + '-bg);border-color:var(--' + r + ')' }), f.who + ' 的栈帧'])); });
    if (!s.frames.length) own.appendChild(h('span', { class: 'hint', text: '现在没有人在栈上借地方' }));
    rg.textContent = '';
    M.SHOW.forEach(function (n) {
      var v = s.regs[n], small = v !== undefined && (n[0] === 'a' || n[0] === 't' || n[0] === 's' && n !== 'sp');
      rg.appendChild(h('tr', { class: last && n in last[2] ? 'ch' : '' }, [h('td', { text: n }), h('td', { text: v === undefined ? '还没用过' : hex(v, 8) }), h('td', { text: small ? String(v | 0) : '' })]));
    });
    cn.textContent = '';
    s.chain.forEach(function (c, i) { cn.appendChild(h('span', { style: 'margin-left:' + i * 14 + 'px', text: (i ? '└ ' : '') + c })); });
  }
  build();
};

/* 纯函数部分：state(程序, k) = 执行完前 k 条之后的样子（和模拟器逐步对照过）。 */
window.LAB_WIDGETS.stackwalk.model = (function () {
  var SHOW = ['sp', 'ra', 'a0', 'a1', 's0', 't0'];
  function state(p, k) {
    var s = { regs: {}, mem: {}, frames: [], chain: ['main'], next: k < p.steps.length ? p.steps[k][0] : p.next };
    for (var i = 0; i < k; i++) {
      var st = p.steps[i], sp = s.regs.sp;
      if (st[4]) { if (st[4][0] === 'call') s.chain.push(st[4][1]); else s.chain.pop(); }
      for (var r in st[2]) s.regs[r] = st[2][r];
      if (sp !== undefined && s.regs.sp < sp) s.frames.push({ who: s.chain[s.chain.length - 1], hi: sp, lo: s.regs.sp, depth: s.frames.length });
      if (sp !== undefined && s.regs.sp > sp) s.frames.pop();
      if (st[3]) s.mem[st[3][0]] = [st[3][1], st[3][2]];
    }
    return s;
  }
  function owner(s, a) { return s.frames.filter(function (f) { return f.lo <= a && a < f.hi; })[0] || null; }
  function nextEvent(p, k) { for (var i = k; i < p.steps.length; i++) if (p.steps[i][4]) return i + 1; return p.steps.length; }
  return { SHOW: SHOW, state: state, owner: owner, nextEvent: nextEvent };
})();
