/* 几件东西过四级流水，每一级各要几个周期由你定。三种等法各画一张时空图，数一数各用多少周期。
   模型照 labs/mext 里的三条流水线写（pipe_stall.sv、pipe_go.sv、pipe_queue.sv），和测试台逐周期的记录对照过。 */
(function () {
  'use strict';
  var DEPTH = 4;                                                            // 队列几格，和 pipe_queue.sv 一样
  var M = {
    /* items：[{gap: 比上一件晚来几个周期, need: [四级各要几个周期]}]。
       返回 {cycles, at: [{周期: 0 – 3 或 'q'}]}，周期从 1 数起；'q' 是在队列里排着，还没轮到第 1 级 */
    run: function (policy, items) {
      var st = [null, null, null, null], q = [], cnt = 0, next = 0, hold = items.length ? items[0].gap : 0, out = 0, t = 0, last = 0, k, v, stall;
      var at = items.map(function () { return {}; });
      function done(s) { return s !== null && s.left === 1; }
      function put(id, k) { return { id: id, left: items[id].need[k] }; }
      while (out < items.length && t < 2000) {
        // 这个周期里各级是谁
        for (k = 0; k < 4; k++) if (st[k]) at[st[k].id][t] = k;
        q.forEach(function (id, n) { at[id][t] = n ? 'q' : 1; });
        v = next < items.length && hold === 0;
        var take = false;
        if (policy === 'stall') {
          stall = st.some(function (s) { return s !== null && s.left > 1; });
          if (stall) st.forEach(function (s) { if (s && s.left > 1) s.left--; });
          else {
            if (st[3]) { out++; last = t; }
            for (k = 3; k > 0; k--) st[k] = st[k - 1] ? put(st[k - 1].id, k) : null;
            st[0] = v ? put(next, 0) : null;
            take = v;
          }
        } else {
          var go = [false, false, false, false], ready = [false, false, false, false, true], head = q.length ? q[0] : null, was = st.slice();
          for (k = 3; k > 0; k--) {
            if (k === 1 && policy === 'queue') { go[1] = head !== null && cnt + 1 === items[head].need[1] && ready[2]; ready[1] = q.length < DEPTH; }
            else { go[k] = done(st[k]) && ready[k + 1]; ready[k] = st[k] === null || go[k]; }
          }
          go[0] = done(st[0]) && ready[1]; ready[0] = st[0] === null || go[0];
          if (go[3]) { out++; last = t; }
          for (k = 3; k >= 0; k--) {
            if (k === 1 && policy === 'queue') continue;
            if (ready[k]) {
              if (k === 0) st[0] = v ? put(next, 0) : null;
              else if (go[k - 1]) st[k] = put(k === 2 && policy === 'queue' ? head : was[k - 1].id, k);
              else st[k] = null;
            } else if (!done(st[k])) st[k].left--;
          }
          if (policy === 'queue') {
            if (go[1]) { q.shift(); cnt = 0; } else if (head !== null && cnt + 1 !== items[head].need[1]) cnt++;
            if (go[0]) q.push(was[0].id);
          }
          take = v && ready[0];
        }
        if (take) { next++; hold = next < items.length ? items[next].gap : 0; } else if (hold) hold--;
        t++;
      }
      return { cycles: last, at: at };
    }
  };

  var NAMES = 'ABCDEFGH', ROLE = ['io', 'ctl', 'comb', 'mem'], TOP = 6, W = 840, L = 40;
  var POLICY = [['stall', '全局停顿'], ['go', '各等各的'], ['queue', '再加队列']];
  function it(s) { return s.split(' ').map(function (w) { return { gap: +w[0], need: [+w[1], +w[2], +w[3], +w[4]] }; }); }
  var SETS = [
    ['正文里的五件', '01114 21131 03111 01111 01111'],
    ['只有一件慢，来得连续', '01111 01151 01111 01111 01111'],
    ['中间有空隙', '01111 01114 31111 01111 01141'],
    ['上游慢，下游也慢', '01511 01111 01111 04111 01111 04111'],
    ['每一级都要 1 个周期', '01111 01111 01111 01111 01111']
  ];

  function elastic(el) {
    var h = window.LAB.h, items = it(SETS[0][1]), pick = 0;
    var tab = h('div'), pic = h('div', { style: 'margin-top:18px' }), say = h('div', { class: 'hint', 'aria-live': 'polite', style: 'margin-top:8px;color:var(--ink2)' });
    function txt(x, y, s, o) { o = o || {}; return h('text', { x: x, y: y, 'font-size': o.size || 12.5, 'text-anchor': o.anchor || 'middle', dy: '.35em', fill: 'var(--' + (o.c || 'ink') + ')', 'font-weight': o.w || 600, 'font-family': o.mono ? 'var(--mono)' : 'var(--font)', text: s }); }

    /* 一格数字：点一下加 1，到顶回到最小；方向键上下加减 */
    function knob(i, k) {
      var lo = k < 0 ? 0 : 1, val = k < 0 ? items[i].gap : items[i].need[k], what = k < 0 ? '晚来几个周期' : '在第 ' + k + ' 级要几个周期';
      function set(v) {
        v = v > TOP ? lo : v < lo ? TOP : v;
        if (k < 0) items[i].gap = v; else items[i].need[k] = v;
        pick = -1; paint(i + ',' + k);
      }
      return h('button', { type: 'button', class: 'b', 'data-knob': i + ',' + k, 'aria-label': NAMES[i] + ' ' + what + '，现在是 ' + val,
        style: 'min-width:40px;padding:3px 8px;font:650 14px var(--mono);' + (val > lo ? 'border-color:var(--' + (k < 0 ? 'ink3' : ROLE[k]) + ');color:var(--' + (k < 0 ? 'ink' : ROLE[k]) + ')' : ''), text: String(val),
        onclick: function () { set(val + 1); },
        onkeydown: function (e) { if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); set(val + (e.key === 'ArrowUp' ? 1 : -1)); } } });
    }
    function table() {
      var head = ['', '晚来', '第 0 级', '第 1 级', '第 2 级', '第 3 级'].map(function (s) { return h('th', { text: s }); });
      return h('table', { class: 'wtable', style: 'width:auto' }, [h('tr', {}, head)].concat(items.map(function (_, i) {
        return h('tr', {}, [h('td', { style: 'font:700 14px var(--mono);padding-right:16px', text: NAMES[i] })].concat([-1, 0, 1, 2, 3].map(function (k) { return h('td', { style: 'padding:3px 12px 3px 0' }, [knob(i, k)]); })));
      })));
    }
    function draw(runs) {
      var n = Math.max.apply(null, runs.map(function (r) { return r.cycles; })), cw = Math.min(38, (W - L - 6) / n), rh = 21, kids = [], y = 4;
      runs.forEach(function (r, p) {
        kids.push(txt(4, y + 9, POLICY[p][1], { anchor: 'start', w: 750, size: 13.5 }));
        kids.push(txt(110, y + 9, r.cycles + ' 个周期', { anchor: 'start', w: 750, size: 13.5, c: r.cycles === Math.min.apply(null, runs.map(function (x) { return x.cycles; })) ? 'mem' : 'hot' }));
        y += 24;
        items.forEach(function (item, i) {
          kids.push(txt(L - 12, y + 8, NAMES[i], { anchor: 'end', mono: true, w: 700 }));
          var first = {}, t, s, x, idle;
          for (t in r.at[i]) {
            s = r.at[i][t]; x = L + (t - 1) * cw;
            if (s === 'q') { kids.push(h('circle', { cx: x + cw / 2, cy: y + 8, r: 2.6, fill: 'var(--ink3)' })); continue; }
            if (first[s] === undefined) first[s] = +t;
            idle = t - first[s] + 1 > item.need[s];
            kids.push(h('rect', { x: x + 1, y: y, width: Math.max(cw - 2, 1), height: rh - 4, rx: 4, fill: 'var(--' + ROLE[s] + '-bg)', stroke: 'var(--' + ROLE[s] + ')', 'stroke-width': 1.3, 'stroke-dasharray': idle ? '3 2.5' : null, opacity: idle ? 0.45 : null }));
            if (cw > 13) kids.push(txt(x + cw / 2, y + 8.5, String(s), { size: 11, mono: true, w: 700, c: ROLE[s] }));
          }
          y += rh;
        });
        y += 14;
      });
      return h('svg', { viewBox: '0 0 ' + W + ' ' + y, width: '100%', role: 'img', 'aria-label': '三种等法的时空图' }, kids);
    }
    function paint(focus) {
      var runs = POLICY.map(function (p) { return M.run(p[0], items); }), c = runs.map(function (r) { return r.cycles; });
      tab.innerHTML = ''; tab.appendChild(table());
      pic.innerHTML = ''; pic.appendChild(draw(runs));
      if (focus) { var b = tab.querySelector('[data-knob="' + focus + '"]'); if (b) b.focus(); }
      say.textContent = '虚线的格子：已经做完，下一级没有位置，只好占着。' + (c[0] === c[1] && c[1] === c[2] ? '这一串三种等法一样快。' : c[1] < c[0] && c[2] === c[1] ? 'bubble 被挤掉了 ' + (c[0] - c[1]) + ' 个周期，队列没有再帮上忙。'
        : c[2] < c[1] ? '小圆点是在队列里排着。' + (c[0] > c[1] ? '各等各的省了 ' + (c[0] - c[1]) + ' 个周期，' : '') + '队列又省了 ' + (c[1] - c[2]) + ' 个：上游趁下游还忙着，先把活做完了。' : '');
      sel.value = String(pick);
      less.disabled = items.length <= 1; more.disabled = items.length >= NAMES.length;
    }
    var sel = h('select', { 'aria-label': '换一串', onchange: function () { pick = +sel.value; if (pick >= 0) { items = it(SETS[pick][1]); paint(); } } },
      SETS.map(function (s, i) { return h('option', { value: i, text: s[0] }); }).concat([h('option', { value: -1, text: '自己改的' })]));
    var more = h('button', { type: 'button', class: 'b', text: '加一件', onclick: function () { items.push({ gap: 0, need: [1, 1, 1, 1] }); pick = -1; paint(); } });
    var less = h('button', { type: 'button', class: 'b', text: '去掉一件', onclick: function () { items.pop(); pick = -1; paint(); } });
    var dice = h('button', { type: 'button', class: 'b', text: '随机', onclick: function () {
      items = items.map(function () { return { gap: Math.random() < 0.25 ? 1 + Math.floor(Math.random() * 3) : 0, need: [0, 1, 2, 3].map(function () { return Math.random() < 0.25 ? 2 + Math.floor(Math.random() * 4) : 1; }) }; });
      pick = -1; paint(); } });
    el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['换一串', sel]), more, less, dice]));
    el.appendChild(h('div', { class: 'hint', text: '点数字改它要几个周期（方向键也行）。' }));
    el.appendChild(tab); el.appendChild(pic); el.appendChild(say);
    paint();
  }
  elastic.model = M; elastic.sets = SETS.map(function (s) { return it(s[1]); });
  window.LAB_WIDGETS.elastic = elastic;
})();
