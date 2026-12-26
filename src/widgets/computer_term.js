// 一台终端：送字节进去，看字符内存（一个圈）、起点 top、光标和屏幕怎样变，还能把一格放大到点。
// 规矩和 computer/rtl/term_ctl.sv、vga_text.sv 一样；computer/page/widget_check.py 拿它和测试台的参考模型、和仿真录下来的截图逐点比过。
// 字库和几段真实的字节流在页面里 id="computer-term" 的 JSON 里。
(function () {
  var N = 2000;
  function Term() { this.reset(); }
  Term.prototype = {
    reset: function () { this.mem = []; for (var i = 0; i < N; i++) this.mem.push(0x0720); this.top = this.cur = this.row = this.col = this.bg = 0; this.fg = 7; this.rev = this.wrap = false; this.on = true; this.st = 'TEXT'; this.args = ''; },
    pen: function () { return this.rev ? this.fg << 4 | this.bg : this.bg << 4 | this.fg; },
    clear: function (a, b) { for (var i = a; i < b; i++) this.mem[(this.top + i) % N] = this.pen() << 8 | 32; },
    go: function (r, c) { this.row = r; this.col = c; this.cur = (this.top + r * 80 + c) % N; this.wrap = false; },
    newline: function () {
      if (this.row < 24) { this.go(this.row + 1, 0); return; }
      this.top = (this.top + 80) % N;                                      // 滚动：只挪起点，再擦掉新露出来的一行
      this.go(24, 0); this.clear(24 * 80, 25 * 80);
    },
    feed: function (c) {
      if (this.st === 'TEXT') {
        if (c === 8) this.go(this.row, Math.max(this.col - 1, 0));
        else if (c === 9) { if (this.col < 79) { var w = this.wrap, k = this.col + 1; while (k % 8 && k < 79) k++; this.go(this.row, k); this.wrap = w; } }
        else if (c === 10) this.newline();
        else if (c === 13) this.go(this.row, 0);
        else if (c === 27) this.st = 'ESC';
        else if (c >= 32 && c < 127 || c >= 0xc0) {
          if (this.wrap) this.newline();
          this.mem[this.cur] = this.pen() << 8 | (c < 128 ? c : 127);
          if (this.col === 79) this.wrap = true; else this.go(this.row, this.col + 1);
        }
      } else if (this.st === 'ESC') {
        this.st = c === 91 ? 'CSI' : c === 40 || c === 41 ? 'SKIP' : 'TEXT'; this.args = '';
        if (c === 99) this.reset();
      } else if (this.st === 'SKIP') this.st = 'TEXT';
      else if (c === 27) this.st = 'ESC';
      else if (c < 0x40 || c >= 127) { if (c >= 48 && c <= 63) this.args += String.fromCharCode(c); }
      else { this.st = 'TEXT'; this.csi(String.fromCharCode(c)); }
    },
    csi: function (last) {
      var v = [0], self = this;
      this.args.split('').forEach(function (c) { if (c === ';') v.push(0); else if (c !== '?') v[v.length - 1] = Math.min(v[v.length - 1] * 10 + c.charCodeAt(0) - 48, 999); });
      if (this.args[0] === '?') { if (v[v.length - 1] === 25) this.on = last === 'h'; return; }
      var n = Math.max(v[0], 1), here = this.row * 80 + this.col;
      if (last === 'A') this.go(Math.max(this.row - n, 0), this.col);
      else if (last === 'B') this.go(Math.min(this.row + n, 24), this.col);
      else if (last === 'C') this.go(this.row, Math.min(this.col + n, 79));
      else if (last === 'D') this.go(this.row, Math.max(this.col - n, 0));
      else if (last === 'H' || last === 'f') this.go(Math.min(n, 25) - 1, v.length > 1 ? Math.min(Math.max(v[1], 1), 80) - 1 : 0);
      else if (last === 'J') this.clear(v[0] === 2 ? 0 : here, N);
      else if (last === 'K') this.clear(here, this.row * 80 + 80);
      else if (last === 'm') v.forEach(function (p) {
        if (p === 0) { self.fg = 7; self.bg = 0; self.rev = false; } else if (p === 1) self.fg |= 8; else if (p === 22) self.fg &= 7; else if (p === 7 || p === 27) self.rev = p === 7;
        else if (p === 39) self.fg = 7; else if (p === 49) self.bg = 0; else if (p >= 30 && p <= 37) self.fg = self.fg & 8 | p - 30; else if (p >= 90 && p <= 97) self.fg = 8 | p - 90;
        else if (p >= 40 && p <= 47) self.bg = p - 40; else if (p >= 100 && p <= 107) self.bg = 8 | p - 100;
      });
    }
  };
  // 4 位的颜色 → 三原色各两位，和 vga_text.sv 的最后几行一样
  function rgb(c) { return [(c & 1 ? 2 : 0) | c >> 3, (c & 2 && c !== 3 ? 2 : 0) | (c & 8 || c === 3 ? 1 : 0), (c & 4 ? 2 : 0) | c >> 3].map(function (v) { return v * 85; }); }
  // 第 y 条扫描线第 x 个点是什么颜色；y = 0 – 399
  function dot(t, font, x, y) {
    var at = (t.top + (y >> 4) * 80 + (x >> 3)) % N, w = t.mem[at], bit = font[(w & 127) << 4 | y & 15] >> 7 - (x & 7) & 1;
    if (t.on && at === t.cur) bit ^= 1;
    return rgb(bit ? w >> 8 & 15 : w >> 12);
  }
  // 把一段字节写成人看得懂的样子
  function spell(b) { return b.map(function (c) { return c === 27 ? 'ESC' : c === 10 ? '\\n' : c === 13 ? '\\r' : c === 8 ? '退格' : c === 9 ? 'Tab' : c === 32 ? '␣' : c < 32 ? '^' + String.fromCharCode(c + 64) : c < 127 ? String.fromCharCode(c) : c.toString(16); }); }

  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.computer_term = function (el) {
    var h = LAB.h, D = JSON.parse(document.getElementById('computer-term').textContent), font = atob(D.font).split('').map(function (c) { return c.charCodeAt(0); });
    var t = new Term(), tape = [], look = 0, said = '';
    var cv = h('canvas', { width: 640, height: 400, role: 'img', 'aria-label': '终端的屏幕，80 列 25 行', style: 'width:100%;max-width:640px;display:block;background:#000;border-radius:6px;cursor:crosshair' });
    var side = h('div', { style: 'flex:1 1 170px;min-width:170px' }), ring = h('div', { class: 'wscroll' }), strip = h('div', { class: 'wrow', style: 'gap:4px;min-height:30px;font:13px var(--mono)', 'aria-live': 'off' }), note = h('div', { class: 'wnote' });
    var inp = h('input', { type: 'text', value: '\\e[1;32mhello\\e[0m, world\\n', 'aria-label': '要送的字节，\\e 是 ESC，\\n 是换行', style: 'flex:1 1 220px;min-width:180px;font:14px var(--mono);padding:5px 8px' });
    function bytes(s) { return s.replace(/\\e/g, '\x1b').replace(/\\n/g, '\n').replace(/\\r/g, '\r').replace(/\\t/g, '\t').split('').map(function (c) { return c.charCodeAt(0) & 255; }); }
    function put(b, why) { tape = tape.concat(b); said = why || ''; draw(); }
    function step(n) { for (; n > 0 && tape.length; n--) { look = t.cur; t.feed(tape.shift()); } draw(); }
    var btn = function (label, f) { return h('button', { class: 'b', type: 'button', onclick: f }, [label]); };
    el.appendChild(h('div', { class: 'wrow' }, D.tapes.map(function (x) { return btn(x.name, function () { tape = []; put(x.fresh ? [27, 99].concat(bytes(x.bytes)) : bytes(x.bytes), x.why); }); })));
    el.appendChild(h('div', { class: 'wrow' }, [inp, btn('放到纸带上', function () { put(bytes(inp.value)); })]));
    el.appendChild(h('div', { class: 'wrow' }, [btn('送一个字节', function () { step(1); }), btn('送完', function () { step(1e9); }), btn('复原', function () { t.reset(); tape = []; said = ''; look = 0; draw(); })]));
    el.appendChild(strip);
    el.appendChild(h('div', { style: 'display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start' }, [h('div', { style: 'flex:3 1 420px;min-width:0' }, [cv]), side]));
    el.appendChild(ring); el.appendChild(note);
    cv.addEventListener('click', function (e) {                            // 点屏幕上的一格，看它的点阵
      var b = cv.getBoundingClientRect(), c = Math.floor((e.clientX - b.left) / b.width * 80), r = Math.floor((e.clientY - b.top) / b.height * 25);
      look = (t.top + Math.min(Math.max(r, 0), 24) * 80 + Math.min(Math.max(c, 0), 79)) % N; draw();
    });

    function draw() {
      var g = cv.getContext('2d'), im = g.createImageData(640, 400), k = 0, x, y, c;
      for (y = 0; y < 400; y++) for (x = 0; x < 640; x++) { c = dot(t, font, x, y); im.data[k++] = c[0]; im.data[k++] = c[1]; im.data[k++] = c[2]; im.data[k++] = 255; }
      g.putImageData(im, 0, 0);
      strip.textContent = '';
      var show = spell(tape.slice(0, 40));
      if (!tape.length) strip.appendChild(h('span', { style: 'color:var(--ink2)' }, ['纸带空了：点上面的按钮，或者自己写一段']));
      show.forEach(function (s, i) { strip.appendChild(h('span', { style: 'border:1px solid var(--line2,var(--line));border-radius:4px;padding:1px 6px;' + (i ? '' : 'background:var(--s1);color:#fff') }, [s])); });
      if (tape.length > 40) strip.appendChild(h('span', { style: 'color:var(--ink2)' }, ['… 还有 ' + (tape.length - 40) + ' 个']));

      // 右边：这一格的 16 位和 8 × 16 个点
      var w = t.mem[look], ch = w & 127, at = (look - t.top + N) % N, s = h('svg', { viewBox: '0 0 98 194', width: 98, height: 194, role: 'img', 'aria-label': '这一格的点阵', style: 'display:block' });
      s.appendChild(h('rect', { x: 0, y: 0, width: 98, height: 194, rx: 5, style: 'fill:rgb(' + rgb(w >> 12) + ');stroke:var(--line2,var(--line))' }));
      for (y = 0; y < 16; y++) for (x = 0; x < 8; x++) s.appendChild(h('rect', { x: 2 + x * 12, y: 2 + y * 12, width: 11, height: 11, rx: 2, style: 'fill:rgb(' + rgb(font[ch << 4 | y] >> 7 - x & 1 ? w >> 8 & 15 : w >> 12) + ')' + (font[ch << 4 | y] >> 7 - x & 1 ? '' : ';stroke:#555;stroke-width:.5') }));
      side.textContent = '';
      side.appendChild(h('div', { style: 'display:flex;gap:12px;flex-wrap:wrap' }, [s, h('div', { style: 'font-size:14px;line-height:1.75;min-width:120px' }, [
        h('div', {}, ['第 ' + look + ' 格']), h('div', {}, ['屏幕第 ' + (Math.floor(at / 80) + 1) + ' 行第 ' + (at % 80 + 1) + ' 列']), h('div', {}, ['内容 ', h('b', { style: 'font-family:var(--mono)' }, [('000' + w.toString(16)).slice(-4)])]),
        h('div', {}, ['底色 ' + (w >> 12) + '，字色 ' + (w >> 8 & 15)]), h('div', {}, ['字符 ' + (ch > 32 && ch < 127 ? '“' + String.fromCharCode(ch) + '”' : ch === 32 ? '空格' : ch)]), h('div', { style: 'color:var(--ink2)' }, ['点一下屏幕，看别的格子'])])]));

      // 下面：字符内存是一个圈，25 段，每段写着它现在是屏幕的第几行
      var m = h('svg', { viewBox: '0 0 820 86', width: 820, height: 86, role: 'img', 'aria-label': '字符内存的 25 段，top 指着第 ' + t.top + ' 格' }), first = t.top / 80, here = Math.floor(t.cur / 80);
      function text(x0, y0, s0, css, anchor) { m.appendChild(h('text', { x: x0, y: y0, 'text-anchor': anchor || 'middle', style: 'fill:var(--ink2);font:12px var(--font);' + (css || ''), text: s0 })); }
      for (k = 0; k < 25; k++) {
        var line = (k - first + 25) % 25;
        m.appendChild(h('rect', { x: 10 + k * 32, y: 28, width: 30, height: 26, rx: 4, style: 'fill:' + (k === here ? 'var(--s2)' : 'var(--paper2)') + ';stroke:var(--line2,var(--line))' }));
        text(25 + k * 32, 46, String(line + 1), k === here ? 'fill:#fff;font-weight:700' : 'fill:var(--ink)');
        if (k % 4 === 0) text(10 + k * 32, 70, String(k * 80), 'font:11px var(--mono)', 'start');
      }
      m.appendChild(h('path', { d: 'M' + (25 + first * 32) + ',26 l-6,-9 h12 z', style: 'fill:var(--s1)' }));
      text(25 + first * 32, 13, 'top = ' + t.top, 'fill:var(--ink);font-weight:700', first < 2 ? 'start' : first > 22 ? 'end' : 'middle');
      text(810, 84, '字符内存：2000 格，每段 80 格；框里的数是它现在显示在屏幕第几行，橙的那段有光标', '', 'end');
      ring.textContent = ''; ring.appendChild(m);
      var st = { TEXT: '等普通字符', ESC: '刚收到 ESC', CSI: '正在收参数' + (t.args ? '“' + t.args + '”' : ''), SKIP: '跳过下一个' }[t.st];
      note.textContent = (said ? said + ' ' : '') + '终端现在：' + st + '；光标在第 ' + (t.row + 1) + ' 行第 ' + (t.col + 1) + ' 列' + (t.wrap ? '，这一行写满了，下一个字符来了才换行' : '') + '；画笔：字色 ' + t.fg + '，底色 ' + t.bg + (t.rev ? '，反色' : '') + '。';
    }
    put(bytes(D.tapes[0].bytes), D.tapes[0].why); step(D.tapes[0].bytes.indexOf('Hello') + 5);      // 停在半路：下一个字节是 ESC，按一下就能接着看
  };
  window.LAB_WIDGETS.computer_term.model = { Term: Term, dot: dot, rgb: rgb };
})();
