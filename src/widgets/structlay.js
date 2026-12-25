/* 结构体量尺：左边写 struct packed 的字段，右边看每个字段占哪几位；改整个数、改一个字段、翻一位，三边一起变。
   算法都在 .model 里：parse 把文字变成字段表，get / put 取出和放回一个字段。拿随机生成的结构体和 Icarus 对照过（tools/tests/test_models.py）。 */
window.LAB_WIDGETS.structlay = function (el, args) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.structlay.model, ROLES = ['ctl', 'data', 'gold', 'mem', 'comb', 'seq', 'io'];
  var SETS = {
    cmd: ['一条命令', 'op_t        op;\nfield_t     field;\nlogic [3:0] lamp;\nlogic [7:0] data;', '5380'],
    cfg: ['一盏灯的设定', 'mode_t      mode;\nlogic [7:0] level;\nlogic [7:0] rate;', '28007'],
    rv: ['RV32 的 R 型指令', 'logic [6:0] funct7;\nlogic [4:0] rs2;\nlogic [4:0] rs1;\nlogic [2:0] funct3;\nlogic [4:0] rd;\nlogic [6:0] opcode;', '003100b3']
  };
  var S = null, V = 0n;
  el.appendChild(h('style', { text:
    '.sl-two{display:grid;grid-template-columns:300px minmax(0,1fr);gap:18px;align-items:start}.sl-two textarea{width:100%;font-size:13.5px;line-height:1.6;padding:8px 10px;resize:vertical}' +
    '.sl-row{display:grid;margin:0 0 12px}.sl-f{border-radius:5px 5px 0 0;text-align:center;font:700 12.5px var(--mono);padding:3px 1px 2px;margin:0 1px;overflow:hidden;white-space:nowrap;line-height:1.35}' +
    '.sl-f small{display:block;font:500 10.5px var(--mono);opacity:.85}.sl-b{border:0;background:var(--paper2);color:var(--ink3);font:600 13px var(--mono);height:28px;margin:0 1px;padding:0;border-radius:0 0 4px 4px;cursor:pointer;min-width:0}' +
    '.sl-b.on{color:var(--ink);font-weight:800;background:var(--accent-bg)}.sl-t{border-collapse:collapse;font:13.5px var(--mono);margin-top:4px}.sl-t th{font:600 12.5px var(--font);color:var(--ink3);text-align:left;padding:2px 18px 2px 0}' +
    '.sl-t td{padding:3px 18px 3px 0}.sl-t input{width:118px;padding:2px 8px}.sl-t i{font-style:normal;display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:8px}' +
    '@media (max-width:760px){.sl-two{grid-template-columns:minmax(0,1fr)}}' }));
  var area = h('textarea', { rows: 7, spellcheck: 'false', 'aria-label': '结构体的字段，一行一个' });
  var hex = h('input', { type: 'text', style: 'width:190px', spellcheck: 'false', 'aria-label': '整个结构体的值，十六进制' });
  var bar = h('div', {}), tab = h('div', { style: 'overflow-x:auto' }), msg = h('div', { class: 'wnote', 'aria-live': 'polite' });
  var pre = h('span', { class: 'seg', role: 'group', 'aria-label': '现成的例子' });
  Object.keys(SETS).forEach(function (k) {
    pre.appendChild(h('button', { type: 'button', 'data-k': k, style: 'font-family:var(--font)', text: SETS[k][0], onclick: function () { area.value = SETS[k][1]; V = BigInt('0x' + SETS[k][2]); read(); mark(k); } }));
  });
  function mark(k) { LAB.$$('button', pre).forEach(function (b) { b.className = b.getAttribute('data-k') === k ? 'on' : ''; }); }
  function role(i) { return ROLES[i % ROLES.length]; }

  function read() {
    var r = M.parse(area.value);
    if (r.error) { S = null; bar.innerHTML = ''; tab.innerHTML = ''; hex.disabled = true; msg.textContent = r.error; return; }
    hex.disabled = false;
    S = r; V &= (1n << BigInt(S.total)) - 1n; msg.textContent = '';
    draw();
  }
  function draw() {
    var n = S.total, top, k;
    if (document.activeElement !== hex) hex.value = V.toString(16).padStart(Math.ceil(n / 4), '0');
    bar.innerHTML = '';
    for (top = n - 1; top >= 0; top -= 32) (function (top) {
      var low = Math.max(0, top - 31), cols = n > 32 ? 32 : n, line = h('div', { class: 'sl-row', style: 'grid-template-columns:repeat(' + cols + ',minmax(0,1fr))' });
      S.fields.forEach(function (f, i) {
        var a = Math.min(f.hi, top), b = Math.max(f.lo, low);
        if (a < b) return;
        var w = a - b + 1, tag = f.hi === f.lo ? String(f.hi) : f.hi + ':' + f.lo;
        line.appendChild(h('div', { class: 'sl-f', title: f.name + ' [' + tag + ']', style: 'grid-row:1;grid-column:' + (top - a + 1) + '/span ' + w + ';background:var(--' + role(i) + '-bg);color:var(--' + role(i) + ')' }, [f.name, h('small', { text: tag })]));
      });
      for (k = top; k >= low; k--) (function (k) {
        var on = V >> BigInt(k) & 1n;
        line.appendChild(h('button', { type: 'button', class: 'sl-b' + (on ? ' on' : ''), style: 'grid-row:2;grid-column:' + (top - k + 1), text: String(on), 'aria-label': '第 ' + k + ' 位', onclick: function () { V ^= 1n << BigInt(k); msg.textContent = ''; draw(); LAB.$$('.sl-b', bar)[n - 1 - k].focus(); } }));
      })(k);
      bar.appendChild(line);
    })(top);
    var t = h('table', { class: 'sl-t' }, [h('tr', {}, ['字段', '位', '宽', '值（可以改）', '十六进制'].map(function (s) { return h('th', { text: s }); }))]);
    S.fields.forEach(function (f, i) {
      var v = M.get(V, f), box = h('input', { type: 'text', value: v.toString(), 'aria-label': f.name + ' 的值', onchange: function () {
        var r = M.number(box.value);
        if (r === null) { msg.textContent = '“' + box.value + '”不是一个数。十进制直接写，十六进制写 0x 开头。'; draw(); return; }
        var cut = r & ((1n << BigInt(f.width)) - 1n);
        V = M.put(V, f, cut);
        msg.textContent = cut === r ? '' : f.name + ' 只有 ' + f.width + ' 位，放不下 ' + r + '，留下来的是 ' + cut + '。';
        draw();
      } });
      t.appendChild(h('tr', {}, [h('td', {}, [h('i', { style: 'background:var(--' + role(i) + ')' }), f.name]), h('td', { text: f.hi === f.lo ? '[' + f.hi + ']' : '[' + f.hi + ':' + f.lo + ']' }),
        h('td', { text: String(f.width) }), h('td', {}, [box]), h('td', { text: "'h" + v.toString(16) })]));
    });
    tab.innerHTML = ''; tab.appendChild(t);
    if (!msg.textContent) msg.textContent = '一共 ' + n + ' 位。写在最前面的 ' + S.fields[0].name + ' 在最高位。';
  }
  hex.addEventListener('input', function () {
    var r = M.number('0x' + hex.value.replace(/^0x/i, ''));
    if (r === null) { msg.textContent = '这里写十六进制。'; return; }
    var cut = r & ((1n << BigInt(S.total)) - 1n);
    msg.textContent = cut === r ? '' : '只有 ' + S.total + ' 位，多出来的高位丢掉了。';
    V = cut; draw();
  });
  hex.addEventListener('blur', function () { if (S) draw(); });
  area.addEventListener('input', function () { mark(''); read(); });
  el.appendChild(h('div', { class: 'wrow' }, [pre, h('label', {}, ['整个的值', hex])]));
  el.appendChild(h('div', { class: 'sl-two' }, [h('div', {}, [area, h('div', { class: 'hint', text: '一行一个字段，可以从自己的代码里整段粘贴过来' })]), h('div', {}, [bar, tab])]));
  el.appendChild(msg);
  var first = SETS[args.set] ? args.set : 'cmd';
  area.value = SETS[first][1]; V = BigInt('0x' + SETS[first][2]); mark(first); read();
};
window.LAB_WIDGETS.structlay.model = {
  KNOWN: { op_t: 2, field_t: 2, mode_t: 2, byte: 8, shortint: 16, int: 32, integer: 32, longint: 64 },
  parse: function (text) {
    var out = [], total = 0, seen = {}, i, parts;
    text = text.replace(/\/\*[\s\S]*?\*\//g, ' ').replace(/\/\/[^\n]*/g, ' ')
      .replace(/\b(typedef\s+)?struct\s+packed\s*(signed|unsigned)?\s*\{/g, ' ').replace(/\}\s*\w*\s*;?/g, ' ');
    parts = text.split(';').map(function (s) { return s.replace(/\s+/g, ' ').trim(); }).filter(Boolean);
    if (!parts.length) return { error: '写一个字段，比如 logic [3:0] lamp;' };
    for (i = 0; i < parts.length; i++) {
      var m = /^([A-Za-z_][\w$]*(?:::[A-Za-z_]\w*)?)( ?(?:signed|unsigned))? ?((?:\[[^\]]*\] ?)*)(.+)$/.exec(parts[i]);
      if (!m) return { error: '看不懂“' + parts[i] + '”。写成 logic [3:0] lamp; 这样。' };
      var type = m[1].replace(/^.*::/, ''), width = 1, dims = m[3].match(/\[[^\]]*\]/g) || [], k, d;
      if (!/^(logic|bit|reg)$/.test(type)) {
        if (!this.KNOWN[type]) return { error: '不认识类型 ' + type + '：先换成同样宽的 logic [n:0]。' };
        width = this.KNOWN[type];
      }
      for (k = 0; k < dims.length; k++) {
        d = /^\[ ?(\d+) ?: ?(\d+) ?\]$/.exec(dims[k]);
        if (!d) return { error: '“' + dims[k] + '”里要写成数字，这里没有参数可以查。' };
        width *= Math.abs(d[1] - d[2]) + 1;
      }
      var names = m[4].split(',');
      for (k = 0; k < names.length; k++) {
        var name = names[k].trim();
        if (!/^[A-Za-z_][\w$]*$/.test(name)) return { error: '“' + name + '”不能当字段的名字。' + (/\[/.test(name) ? '写在名字后面的维度是不打包的，struct packed 里不能用。' : '') };
        if (seen[' ' + name]) return { error: '有两个字段都叫 ' + name + '。' };
        seen[' ' + name] = 1;
        out.push({ name: name, width: width }); total += width;
      }
    }
    if (total > 64) return { error: '一共 ' + total + ' 位，这里最多画 64 位。' };
    var hi = total - 1;
    out.forEach(function (f) { f.hi = hi; f.lo = hi - f.width + 1; hi = f.lo - 1; });
    return { fields: out, total: total };
  },
  get: function (v, f) { return v >> BigInt(f.lo) & ((1n << BigInt(f.width)) - 1n); },
  put: function (v, f, x) { var m = ((1n << BigInt(f.width)) - 1n) << BigInt(f.lo); return v & ~m | x << BigInt(f.lo) & m; },
  number: function (s) { s = s.replace(/[_\s]/g, ''); return /^(\d+|0x[0-9a-f]+)$/i.test(s) ? BigInt(s) : null; }
};
