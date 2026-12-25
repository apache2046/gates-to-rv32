/* 地址走到哪里：敲一个地址，看它怎样一层一层译码，落到哪个设备的哪个寄存器。
   地址表嵌在页面里（#soc-map-data），由 src/gens/soc.py 从 soc_top.sv 和 soc.h 读出来，所以和硬件总是一致。
   译码在 model.decode 里；和 RTL 对过：同一批地址，硬件报访问错误的恰好是这里说“没有人认领”的。 */
window.LAB_WIDGETS.mmio = function (el) {
  'use strict';
  var h = LAB.h, M = window.LAB_WIDGETS.mmio.model;
  var D = JSON.parse(document.getElementById('soc-map-data').textContent);
  var addr = 0x10010000, task = -1, done = 0;
  var TASKS = [
    ['点亮 GPIO 上的灯，要写哪个地址？', 0x10010000, 'GPIO 从 0x1001_0000 开始，OUT 是它的第一个寄存器。'],
    ['想知道串口现在能不能再发一个字节，读哪个地址？', 0x10000005, 'UART 从 0x1000_0000 开始，状态寄存器 LSR 是 5 号字节。'],
    ['读现在的时间（低 32 位），读哪个地址？', 0x0200bff8, 'CLINT 从 0x0200_0000 开始，mtime 在偏移 0xbff8。'],
    ['让 GPIO 的 3 号引脚在从 1 变 0 的时候中断，写哪个地址？', 0x1001000c, 'IE_FALL 的偏移是 0x0c。写进去的数是 8，也就是第 3 位为 1。'],
    ['PLIC 告诉你是谁在中断，读哪个地址？', 0x0c200004, 'claim 寄存器在 PLIC 里偏移 0x20_0004，所以 PLIC 需要 4 MiB。'],
    ['处理器复位以后，第一条指令从哪个地址取？', 0x80000000, 'RAM 的第一个字。链接脚本把 crt0 放在了那里。']
  ];
  var input = h('input', { type: 'text', size: 12, spellcheck: 'false', 'aria-label': '地址，十六进制' });
  input.addEventListener('input', function () { var v = M.parse(input.value); if (v !== null) { addr = v; paint(true); } });
  var TRY = [[0x10010000, 'GPIO'], [0x10000005, '串口状态'], [0x80000100, 'RAM 里'], [0x80020000, 'RAM 的后面'], [0x10080000, '没有设备'], [0x0c200004, 'PLIC']];
  var tries = h('span', { style: 'display:inline-flex;flex-wrap:wrap;gap:6px' });
  TRY.forEach(function (t) { tries.appendChild(h('button', { type: 'button', class: 'b', text: t[1], onclick: function () { addr = t[0]; paint(); } })); });
  var steps = h('div', { class: 'tbl' }), verdict = h('div', { class: 'wnote', 'aria-live': 'polite' });
  var ask = h('span', {}), said = h('div', { class: 'wnote', 'aria-live': 'polite' });
  var next = h('button', { type: 'button', class: 'b', text: '出一道题', onclick: function () { task = (task + 1) % TASKS.length; ask.textContent = TASKS[task][0]; said.textContent = '在上面敲地址，然后按“对答案”。'; said.style.color = ''; } });
  var check = h('button', { type: 'button', class: 'b', text: '对答案', onclick: function () {
    if (task < 0) { said.textContent = '先按“出一道题”。'; return; }
    var ok = addr === TASKS[task][1];
    if (ok) done++;
    said.style.color = ok ? '' : 'var(--hot)';
    said.textContent = ok ? '对。' + TASKS[task][2] : '不对。0x' + M.hex(addr) + ' 是：' + M.decode(D, addr).say + '。再想想。';
  } });
  el.appendChild(h('div', { class: 'wrow' }, [h('label', {}, ['地址 ', input]), h('span', { class: 'hint', text: '试几个：' }), tries]));
  el.appendChild(steps);
  el.appendChild(verdict);
  el.appendChild(h('div', { class: 'wrow' }, [next, check, ask]));
  el.appendChild(said);

  function row(cells, on, head) {
    return h('tr', {}, cells.map(function (c, i) {
      return h(head ? 'th' : 'td', { class: i ? 'c' : '', style: on ? 'background:var(--ctl-bg)' : '' }, [i && !head ? h('code', { text: c }) : c]);
    }));
  }
  function paint(typing) {
    if (!typing) input.value = '0x' + M.hex(addr);
    var r = M.decode(D, addr);
    steps.textContent = '';
    var t = h('table'), body = h('tbody');
    t.appendChild(h('thead', {}, [row(['谁来认', '掩码', '地址 & 掩码', '要等于'], false, true)]));
    r.rows.forEach(function (x) { body.appendChild(row([x.name, x.mask, x.got, x.want], x.hit)); });
    t.appendChild(body);
    steps.appendChild(t);
    verdict.style.color = r.fault ? 'var(--hot)' : '';
    verdict.textContent = '0x' + M.hex(addr) + '：' + r.say + '。' + r.more;
  }
  paint();
};
window.LAB_WIDGETS.mmio.model = {
  hex: function (v) { var s = (v >>> 0).toString(16); while (s.length < 8) s = '0' + s; return s.slice(0, 4) + '_' + s.slice(4); },
  parse: function (s) {
    s = s.trim().toLowerCase().replace(/_/g, '').replace(/^0x/, '');
    return /^[0-9a-f]{1,8}$/.test(s) ? parseInt(s, 16) : null;
  },
  /* D：{ram: [起点, 大小], bridge: [起点, 大小], dev: [[名字, 中文, 起点, 大小, [[偏移, 字节数, 寄存器, 说明]]]]} */
  decode: function (D, addr) {
    var self = window.LAB_WIDGETS.mmio.model, rows = [];
    function match(name, base, size) {
      var mask = (0x100000000 - size) >>> 0, got = (addr & mask) >>> 0, hit = got === base;
      rows.push({ name: name, mask: self.hex(mask), got: self.hex(got), want: self.hex(base), hit: hit });
      return hit;
    }
    var ram = match('crossbar：RAM', D.ram[0], D.ram[1]), bridge = match('crossbar：APB 桥', D.bridge[0], D.bridge[1]), dev = null;
    if (bridge) D.dev.forEach(function (d) { if (match('桥：' + d[1], d[2], d[3])) dev = d; });
    if (ram) return { rows: rows, fault: false, say: 'RAM 的第 ' + ((addr - D.ram[0]) >>> 2) + ' 个字，第 ' + (addr & 3) + ' 个字节', more: '最高位是 1，处理器会先在 cache 里找。' };
    if (!dev) return { rows: rows, fault: true, say: '没有人认领', more: bridge ? '桥回答“出错”，处理器引发访问错误异常。' : 'crossbar 里自带的默认从设备回答“出错”，处理器引发访问错误异常。' };
    var off = addr - dev[2], reg = null;
    dev[4].forEach(function (r) { if (off >= r[0] && off < r[0] + r[1] && !reg) reg = r; });
    if (dev[0] === 'PLIC' && off < 128) reg = [off & ~3, 4, 'PLIC_PRIORITY(' + (off >> 2) + ')', '这一号中断源的优先级'];
    var both = dev[4].filter(function (r) { return reg && r[0] === reg[0] && r[2] !== reg[2]; }).map(function (r) { return r[2]; });
    var part = reg && reg[1] === 4 && off & 3 ? '（它的第 ' + (off & 3) + ' 个字节）' : '';
    return { rows: rows, fault: false, say: dev[1] + (reg ? ' 的 ' + reg[2] + (both.length ? '，写的时候是 ' + both[0] : '') + part : '，这个偏移上没有寄存器'),
      more: (reg && reg[3] ? reg[3] + '。' : '') + '最高位是 0，不经过 cache，每次读写都真的到设备。' };
  }
};
