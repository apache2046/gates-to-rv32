/* 能玩的贪吃蛇，规则和项目的需求表一样（连随机数都一样）。规则在 model 里，和 soc/accept_snake.py 里的模型对过几千局随机的按键。 */
window.LAB_WIDGETS.snakeplay = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.snakeplay.model, C = 16, s = M.start(11), timer = null, gap = 84;
  var cv = h('canvas', { width: 640, height: 480, tabindex: 0, role: 'application', 'aria-label': '贪吃蛇：点一下画面，用 W A S D 或方向键走，R 重来', style: 'width:100%;max-width:640px;display:block;margin:0 auto;border-radius:8px;cursor:pointer' });
  var say = h('div', { class: 'wnote', 'aria-live': 'polite' }), g = cv.getContext('2d');
  var KEY = { w: 'w', a: 'a', s: 's', d: 'd', r: 'r', arrowup: 'w', arrowleft: 'a', arrowdown: 's', arrowright: 'd' };
  function press(k) {
    var dead = !s.alive;
    M.press(s, k);
    if (s.running && !timer) timer = setInterval(tick, gap);
    if (dead && s.alive) say.textContent = '新的一局。按 W、S 或 D 开始。';
    paint();
  }
  function tick() {
    if (!document.body.contains(el)) { clearInterval(timer); timer = null; return; }
    var before = s.score;
    M.step(s);
    if (!s.alive) { clearInterval(timer); timer = null; say.textContent = '撞上了，' + s.score + ' 分，' + s.body.length + ' 节。按 R 重来。'; }
    else if (s.score !== before) say.textContent = s.score + ' 分，' + s.body.length + ' 节。';
    paint();
  }
  cv.addEventListener('keydown', function (e) { var k = KEY[e.key.toLowerCase()]; if (k) { e.preventDefault(); press(k); } });
  cv.addEventListener('click', function () { cv.focus(); });
  function box(x, y, c, seam) { g.fillStyle = c; g.fillRect(x * C + seam, y * C + seam, C - seam, C - seam); }
  function paint() {
    g.fillStyle = '#101820'; g.fillRect(0, 0, 640, 480);
    g.font = '700 22px ui-monospace, Menlo, Consolas, monospace'; g.textBaseline = 'middle';
    g.fillStyle = '#ffffff'; g.fillText('SCORE ' + String(s.score).padStart(4, '0'), 10, 17);
    if (!s.alive) { g.fillStyle = '#e04030'; g.fillText('GAME OVER', 320, 17); }
    for (var x = 0; x < 40; x++) { box(x, 2, '#607080', 0); box(x, 29, '#607080', 0); }
    for (var y = 2; y < 30; y++) { box(0, y, '#607080', 0); box(39, y, '#607080', 0); }
    box(s.food[0], s.food[1], '#e04030', 2);
    s.body.forEach(function (c, i) { if (i) box(c[0], c[1], '#40c060', 2); });
    box(s.body[0][0], s.body[0][1], '#f0d040', 2);
  }
  var pad = h('div', { class: 'wrow', style: 'justify-content:center' });
  [['a', '←'], ['w', '↑'], ['s', '↓'], ['d', '→'], ['r', '重来']].forEach(function (k) { pad.appendChild(h('button', { type: 'button', class: 'b', text: k[1], 'aria-label': { a: '左', w: '上', s: '下', d: '右', r: '重来' }[k[0]], onclick: function () { press(k[0]); } })); });
  var seg = h('span', { class: 'seg' });
  [[84, '每秒 12 格'], [168, '慢一半']].forEach(function (v) {
    seg.appendChild(h('button', { type: 'button', class: v[0] === gap ? 'on' : '', text: v[1], onclick: function () {
      gap = v[0];
      Array.prototype.forEach.call(seg.children, function (b) { b.className = b === this ? 'on' : ''; }, this);
      if (timer) { clearInterval(timer); timer = setInterval(tick, gap); }
    } }));
  });
  pad.appendChild(seg);
  el.appendChild(cv); el.appendChild(pad); el.appendChild(say);
  say.textContent = '点一下画面，按 W、S 或 D 开始（方向键也行）。';
  paint();
};
window.LAB_WIDGETS.snakeplay.model = {
  D: { d: [1, 0], s: [0, 1], a: [-1, 0], w: [0, -1] }, BACK: { d: 'a', a: 'd', w: 's', s: 'w' },
  start: function (seed) { var s = { rng: seed }; this.reset(s); return s; },
  reset: function (s) { s.body = [[20, 24], [19, 24], [18, 24], [17, 24]]; s.face = 'd'; s.keys = []; s.score = 0; s.alive = true; s.running = false; this.place(s); },
  on: function (list, x, y) { return list.some(function (c) { return c[0] === x && c[1] === y; }); },
  place: function (s) {
    do {
      var x = s.rng;
      x = (x ^ (x << 13)) >>> 0; x = (x ^ (x >>> 17)) >>> 0; x = (x ^ (x << 5)) >>> 0;
      s.rng = x; s.food = [1 + x % 38, 3 + (x >>> 16) % 26];
    } while (this.on(s.body, s.food[0], s.food[1]));
  },
  press: function (s, k) {
    if (k === 'r') { if (!s.alive) this.reset(s); return; }
    if (s.alive && s.keys.length < 2 && (s.running || k !== 'a')) { s.keys.push(k); s.running = true; }
  },
  step: function (s) {
    while (s.keys.length) { var k = s.keys.shift(); if (k !== s.face && k !== this.BACK[s.face]) { s.face = k; break; } }
    var x = s.body[0][0] + this.D[s.face][0], y = s.body[0][1] + this.D[s.face][1];
    if (x === 0 || x === 39 || y === 2 || y === 29 || this.on(s.body.slice(0, -1), x, y)) { s.alive = s.running = false; return; }
    s.body.unshift([x, y]);
    if (x === s.food[0] && y === s.food[1]) { s.score += 10; this.place(s); } else s.body.pop();
  }
};
