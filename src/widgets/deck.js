/* 复习卡片：五格间隔重复（Leitner）。答对进下一格，答错退回起点；第 1 – 5 格分别隔 1、2、4、8、16 天再出现。
   状态只存在浏览器里：svrv.deck = {卡片键: [格, 下次到期的日序号]}，第 0 格是今天答错、还没有重新答对的；
   svrv.deck.new = 日序号:今天已经加进来几张新卡（刷新页面、换范围都接着算）。 */
LAB_WIDGETS.deck = function (el, args) {
  'use strict';
  var h = LAB.h, D = JSON.parse(document.getElementById(args.data).textContent), GAP = [0, 1, 2, 4, 8, 16], PER_DAY = 20;
  function day() { return Math.floor((Date.now() - new Date().getTimezoneOffset() * 60000) / 86400000); }
  var today = day(), more = 0, st = {}, part = LAB.store.get('deck.part', ''), mode = LAB.store.get('deck.mode', 'done');
  try { st = JSON.parse(LAB.store.get('deck', '{}')); } catch (e) { st = {}; }
  function save() { LAB.store.set('deck', JSON.stringify(st)); }
  function inScope(c) { return (!part || c.p === part) && (mode === 'all' || LAB.done[c.c] || st[c.k]); }
  var queue = [], cur = null, shown = false, seen = 0;
  function added() { var p = LAB.store.get('deck.new', '').split(':'); return +p[0] === today ? +p[1] : 0; }
  function build() {
    today = day();
    var due = [], fresh = [];
    D.cards.forEach(function (c) { if (!inScope(c)) return; var s = st[c.k]; if (!s) fresh.push(c); else if (s[1] <= today) due.push(c); });
    due.sort(function (a, b) { return st[a.k][0] - st[b.k][0]; });
    queue = due.concat(fresh.slice(0, Math.max(0, PER_DAY + more - added())));
    seen = 0; next();
  }
  function next() { cur = queue.shift() || null; shown = false; draw(); }
  function rate(ok) {
    var s = st[cur.k], box = ok ? Math.min(5, (s ? s[0] : 0) + 1) : 0;       /* 今天答错过的，再答对也只进第 1 格：明天还会见到它 */
    if (!s) LAB.store.set('deck.new', today + ':' + (added() + 1));
    st[cur.k] = [box, today + GAP[box]];
    if (!ok) queue.splice(Math.min(queue.length, 4), 0, cur);
    save(); seen++; next();
  }
  var top = h('div', { class: 'wrow' }), face = h('div', { class: 'deckface', tabindex: '0' }), btns = h('div', { class: 'wrow' }), foot = h('div', { class: 'decksum' });
  function sel(label, value, options, fn) {
    var s = h('select', { onchange: function () { fn(s.value); build(); } }, options.map(function (o) { var x = h('option', { value: o[0], text: o[1] }); if (o[0] === value) x.selected = true; return x; }));
    return h('label', {}, [label, s]);
  }
  top.appendChild(sel('范围', part, [['', '全书']].concat(D.parts), function (v) { part = v; LAB.store.set('deck.part', v); }));
  top.appendChild(sel('包括', mode, [['done', '已学完的章'], ['all', '全部章']], function (v) { mode = v; LAB.store.set('deck.mode', v); }));
  function draw() {
    face.innerHTML = ''; btns.innerHTML = '';
    var boxes = [0, 0, 0, 0, 0, 0], total = 0;
    D.cards.forEach(function (c) { if (inScope(c)) { total++; boxes[st[c.k] ? Math.max(1, st[c.k][0]) : 0]++; } });
    foot.textContent = '这个范围共 ' + total + ' 张；还没看过 ' + boxes[0] + '，第 1 – 5 格各有 ' + boxes.slice(1).join('、') + ' 张。今天还剩 ' + (queue.length + (cur ? 1 : 0)) + ' 张。';
    if (!cur) {
      face.appendChild(h('p', { class: 'hint', text: total ? '今天的卡片都过完了，明天再来。' : '还没有标记为“已学完”的章。学完一章后点章末的按钮，它的卡片就会出现在这里；也可以把上面的“包括”改成“全部章”。' }));
      if (boxes[0]) btns.appendChild(h('button', { class: 'b', type: 'button', text: '今天再加 ' + Math.min(PER_DAY, boxes[0]) + ' 张新卡', onclick: function () { more += PER_DAY; build(); } }));
      return;
    }
    var q = h('div', { class: 'dq' }); q.innerHTML = cur.q; face.appendChild(q);
    if (shown) {
      var a = h('div', { class: 'da' }); a.innerHTML = cur.a; face.appendChild(a);
      face.appendChild(h('p', { class: 'hint' }, ['出自 ', h('a', { href: cur.h, text: cur.l + '《' + cur.t + '》' })]));
      btns.appendChild(h('button', { class: 'b', type: 'button', text: '没想起来（1）', onclick: function () { rate(false); } }));
      btns.appendChild(h('button', { class: 'b primary', type: 'button', text: '想起来了（2）', onclick: function () { rate(true); } }));
    } else btns.appendChild(h('button', { class: 'b primary', type: 'button', text: '翻面（空格）', onclick: flip }));
  }
  function flip() { shown = true; draw(); }
  face.addEventListener('click', function (e) { if (cur && !shown && e.target.tagName !== 'A') flip(); });
  document.addEventListener('keydown', function (e) {
    if (!cur || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || document.querySelector('.finder.on')) return;
    if (e.key === ' ' && !shown) { e.preventDefault(); flip(); } else if (shown && e.key === '1') rate(false); else if (shown && e.key === '2') rate(true);
  });
  var reset = h('button', { class: 'b', type: 'button', text: '清空进度', onclick: function () { if (confirm('把所有卡片的进度清空，从头开始？')) { st = {}; more = 0; LAB.store.set('deck.new', ''); save(); build(); } } });
  foot.style.marginRight = 'auto';
  [top, face, btns, h('div', { class: 'wrow' }, [foot, reset])].forEach(function (x) { el.appendChild(x); });
  build();
};
