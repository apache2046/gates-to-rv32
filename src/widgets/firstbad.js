/* 找第一个错：给一张逐周期的表（来自一份写错的设计的真实仿真），点出最早的那个错。
   数据由 @gen fsmd_puzzles 写进页面：[{title, rule:[…], cols:[…], rows:[[…]…], first:行号, wrong:[[行,列]…], own:[[行,列]…], why}]
     wrong 是和好的设计不一样的格子；own 是其中“照上一行往下算也不对”的格子，也就是错误自己又犯了一次，不是被带错的。 */
window.LAB_WIDGETS.firstbad = function (el, args) {
  'use strict';
  var h = LAB.h, P = JSON.parse(document.getElementById(args.data).textContent), cur = 0, found = [], tries = 0;
  var seg = h('span', { class: 'seg', role: 'group', 'aria-label': '选一题' }, P.map(function (p, i) {
    return h('button', { type: 'button', text: p.title, style: 'font-family:var(--font)', onclick: function () { cur = i; tries = 0; paint(); tell(''); } });
  }));
  var rule = h('ul', { style: 'margin:8px 0 4px;padding-left:22px;font-size:14.8px' }), box = h('div', { style: 'overflow-x:auto' });
  var say = h('div', { 'aria-live': 'polite', style: 'margin-top:12px;padding:8px 14px;border-radius:9px;background:var(--accent-bg);font-size:14.8px;min-height:2.9em' });
  function has(list, r, c) { return list.some(function (x) { return x[0] === r && x[1] === c; }); }
  function tell(kind, text) {
    say.style.background = kind === 'good' ? 'var(--mem-bg)' : kind === 'bad' ? 'var(--hot-bg)' : 'var(--accent-bg)';
    say.textContent = text || (found.indexOf(cur) >= 0 ? P[cur].why : '从第 1 行往下，照着上面的规则一行一行手算，点出最早算错的那一格。');
  }
  function pick(r, c) {
    var p = P[cur], name = '第 ' + r + ' 个周期的 ' + p.cols[c];
    tries++;
    if (!has(p.wrong, r, c)) tell('', name + ' 是对的：照上一行往下算，就该是它。');
    else if (r === p.first) { if (found.indexOf(cur) < 0) found.push(cur); tell('good', '就是它。' + p.why); }
    else if (has(p.own, r, c)) tell('bad', name + ' 确实不对，同样的错在这里又犯了一次。可它不是最早的，再往上找。');
    else tell('bad', name + ' 和正确答案不一样，可是照它的上一行往下算，这一步没有算错：它是被前面带错的。再往上找。');
    mark(r, c);
  }
  function mark(r, c) {
    LAB.$$('button.cell', box).forEach(function (b) {
      var on = +b.getAttribute('data-r') === r && +b.getAttribute('data-c') === c;
      b.style.outline = on ? '2.5px solid var(--accent)' : 'none';
    });
  }
  function paint() {
    var p = P[cur];
    LAB.$$('button', seg).forEach(function (b, i) { b.className = i === cur ? 'on' : ''; b.setAttribute('aria-pressed', i === cur); });
    rule.textContent = '';
    p.rule.forEach(function (t) { rule.appendChild(h('li', { text: t })); });
    box.textContent = '';
    box.appendChild(h('table', { class: 'wtable', style: 'width:auto' }, [h('tr', {}, ['周期'].concat(p.cols).map(function (t) { return h('th', { text: t, style: 'padding-right:20px' }); }))].concat(p.rows.map(function (row, r) {
      return h('tr', {}, [h('td', { text: String(r), style: 'color:var(--ink3);font:500 13px var(--mono);padding-right:20px' })].concat(row.map(function (v, c) {
        var st = 'font:650 13.5px var(--mono);padding:3px 12px;border-radius:6px;border:1px solid var(--line);background:var(--paper2);color:var(--ink);cursor:pointer;min-width:58px';
        return h('td', { style: 'padding:3px 12px 3px 0' }, [r === 0 ? h('span', { text: v, style: 'font:650 13.5px var(--mono);color:var(--ink3);padding:3px 13px' })
          : h('button', { type: 'button', class: 'cell', 'data-r': r, 'data-c': c, text: v, style: st, 'aria-label': '第 ' + r + ' 个周期 ' + p.cols[c] + ' ' + v, onclick: function () { pick(r, c); } })]);
      })));
    }))));
  }
  el.appendChild(h('div', { class: 'wrow' }, [seg]));
  el.appendChild(rule); el.appendChild(box); el.appendChild(say);
  paint(); tell('');
};
