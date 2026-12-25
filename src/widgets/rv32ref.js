/* 《RV32 指令卡》的查询框。按名字、说明里的词、类别查；贴进一个机器码，就认出是哪条指令，并把各个字段的值填到卡片上。
   查的时候页面只剩下找到的东西：指令卡，和伪指令、寄存器、CSR、异常几张表里的行。

   前一半（LAB.icard）只算不画：一张卡是 {name, operands, size, mask, match, parts: [[最高位, 最低位, 字段名], …]}，
   由 tools/isacards.py --check 在 node 里和模拟器的反汇编对照。后一半是界面，卡片和表在构建时就写进页面了（src/gens/rv32ref.py）。 */
(function () {
  'use strict';
  const LAB = window.LAB = window.LAB || {};
  const ABI = 'zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6'.split(' ');
  const ones = v => { let n = 0; for (; v; v &= v - 1) n++; return n; };
  const cut = (raw, hi, lo) => Math.floor(raw / 2 ** lo) % 2 ** (hi - lo + 1);

  /* 机器码是哪张卡：固定的位都对得上，固定位最多的优先（c.addi16sp 先于 c.lui） */
  function find(cards, raw) {
    const size = (raw & 3) === 3 ? 4 : 2;
    if (size === 2 && raw > 0xFFFF || raw === 0) return null;                          // 全 0 是规范特地留出来的非法指令，不是立即数为 0 的 c.addi4spn
    return cards.filter(c => c.size === size && ((raw & c.mask) >>> 0) === c.match).sort((a, b) => ones(b.mask) - ones(a.mask))[0] || null;
  }
  /* 立即数那一段的字段名写着每一位的去处：imm[12|10:5] → [12, 10, 9, 8, 7, 6, 5] */
  function places(label) {
    const m = /\[(.*)\]/.exec(label);
    return m && m[1].split('|').flatMap(p => { const [a, b] = p.split(':').map(Number); return b === undefined ? [a] : Array.from({ length: a - b + 1 }, (_, k) => a - k); });
  }
  /* 各个字段的值：寄存器给名字，立即数拼好、做过符号扩展 */
  function read(card, raw) {
    const f = {};
    let imm = 0, top = 0, signed = false;
    for (const [hi, lo, label] of card.parts) {
      if (!label) continue;
      const v = cut(raw, hi, lo), at = places(label), n = hi - lo + 1;
      if (at) { at.forEach((bit, k) => { imm += (v >> n - 1 - k & 1) * 2 ** bit; top = Math.max(top, bit); }); signed = signed || label[0] === 'i'; } else if (/^r[ds]/.test(label)) label.replace(/'/g, '').split('/').forEach(r => { f[r] = ABI[v + (label.includes("'") ? 8 : 0)]; }); else f[label] = v;
    }
    if (signed && imm >= 2 ** top) imm -= 2 * 2 ** top;
    f.imm = imm;
    return f;
  }
  /* 汇编写法。csrName(编号) 给出 CSR 的名字；没有就写编号 */
  function text(card, raw, csrName) {
    const f = read(card, raw), set = v => 'iorw'.split('').filter((c, k) => v >> 3 - k & 1).join('') || '0', order = 'aq' in f ? ['', '.rl', '.aq', '.aqrl'][f.aq * 2 + f.rl] : '';
    const word = {
      rd: () => f.rd, rs1: () => f.rs1, rs2: () => f.rs2, uimm: () => 'uimm' in f ? f.uimm : f.imm, imm: () => f.imm, shamt: () => 'shamt' in f ? f.shamt : f.imm, pred: () => set(f.pred), succ: () => set(f.succ),
      csr: () => csrName && csrName(f.csr) || '0x' + f.csr.toString(16), 目标: () => `. ${f.imm < 0 ? '-' : '+'} ${Math.abs(f.imm)}`, imm20: () => '0x' + (Math.floor(f.imm / 4096) & 0xFFFFF).toString(16)
    };
    return (card.name + order + ' ' + card.operands.replace(/rd|rs1|rs2|imm20|uimm|imm|shamt|csr|pred|succ|目标/g, w => word[w]())).trim();
  }
  LAB.icard = { find, read, text, cut };

  // ═════════════════════════ 界面 ═════════════════════════
  const KINDS = [['', '全部'], ['rv32i', 'RV32I'], ['m', 'M 乘除'], ['a', 'A 原子'], ['csr', 'CSR 和特权'], ['c', 'C 压缩'], ['zbb', 'Zbb 位操作'], ['pseudo', '伪指令'], ['regs', '寄存器'], ['trap', '异常和中断']];
  const KIND_OF = { zicsr: 'csr', zifencei: 'csr', 特权级: 'csr' };
  /* 表里的行也能查。每张表：类名、类别、一行有哪些名字 */
  const range = s => { const m = /^([a-z])(\d+) – [a-z](\d+)$/.exec(s); return m ? Array.from({ length: m[3] - m[2] + 1 }, (_, k) => m[1] + (+m[2] + k)) : s.split(' / '); };
  const TABLES = [['.icp', 'pseudo', c => [c[1].split(/[ ,]/)[0]]], ['.icr', 'regs', c => [...range(c[0]), ...range(c[1])]], ['.icc', 'csr', c => [c[1], c[0].toLowerCase()]], ['.ict', 'trap', c => [c[0], c[1], c[2]]]];

  (window.LAB_WIDGETS = window.LAB_WIDGETS || {}).rv32ref = function (el) {
    const h = LAB.h, $$ = LAB.$$, box = el.closest('.widget'), page = box.parentNode, flow = [];
    for (let x = box.nextElementSibling; x; x = x.nextElementSibling) if (!/^(NAV|FOOTER)$/.test(x.tagName)) flow.push(x);

    // ───────── 能查到的东西：{at 元素, box 外面那一层, names, words, kind} ─────────
    const outer = x => { while (x.parentNode !== page) x = x.parentNode; return x; };
    const cards = $$('.ic').map(at => {
      const [mask, match, size] = at.getAttribute('data-c').split(',').map(Number), cells = $$('.bar span', at), name = at.getAttribute('data-n'), ext = at.getAttribute('data-x');
      return { at, box: outer(at), names: [name], words: at.getAttribute('data-k'), kind: KIND_OF[ext] || ext, cells, mask, match, size, name, operands: at.getAttribute('data-o'), parts: cells.map(s => [...s.getAttribute('data-b').split(',').map(Number), s.getAttribute('data-l')]) };
    });
    const rows = TABLES.flatMap(([cls, kind, names]) => $$(cls).flatMap(table => {
      let title = '';
      return $$('tbody tr', table).map(at => {
        const c = [...at.cells].map(x => x.textContent), all = c.join(' ').toLowerCase();
        if (kind === 'pseudo') { title = c[0] || title; if (!c[0]) at.cells[0].appendChild(h('b', { class: 'dup', text: title })); }
        return { at, box: outer(table), names: names(c).map(s => s.toLowerCase()), words: all + ' ' + title.toLowerCase(), kind, title };
      });
    }));
    const items = [...cards, ...rows], csrs = new Map(rows.filter(r => r.kind === 'csr').map(r => [parseInt(r.names[1], 16), r.names[0]]));
    const heads = new Map();                                                        // 每一块上面的大标题、小标题
    let h2 = null, h3 = null;
    for (const x of flow) { if (x.tagName === 'H2') { h2 = x; h3 = null; } else if (x.tagName === 'H3') h3 = x; else heads.set(x, [h2, h3].filter(Boolean)); }

    // ───────── 查询框 ─────────
    const input = h('input', { type: 'search', placeholder: '名字、说明里的词，或者一个机器码：addi、除以 0、mstatus、0xffe50513', 'aria-label': '查指令', spellcheck: 'false', autocomplete: 'off', oninput: () => { wide = false; go(); }, onkeydown: e => { if (e.key === 'Escape' && input.value) { e.preventDefault(); input.value = ''; go(); } } });
    const count = h('span', { class: 'n', role: 'status', 'aria-live': 'polite' }), said = h('div', { class: 'no' });
    const chips = h('div', { class: 'chips', role: 'group', 'aria-label': '只看一类' }, KINDS.map(([k, t]) => h('button', { type: 'button', 'data-k': k, text: t, onclick: () => { kind = k; if (codeOf(input.value) !== null) input.value = ''; go(); } })));
    let kind = '', wide = false, filled = null, back = null;
    [h('div', { class: 'row' }, [input, count]), chips, said].forEach(x => el.appendChild(x));

    /* 像不像机器码：0x 开头，或者正好 4 位、8 位十六进制数。名字优先（add、beef 这样的词也可能是十六进制） */
    function codeOf(s) {
      const q = s.trim().toLowerCase().replace(/_/g, '');
      return /^(?:0x[0-9a-f]{1,8}|[0-9a-f]{8}|[0-9a-f]{4})$/.test(q) && !items.some(i => i.names.includes(q)) ? parseInt(q, 16) : null;
    }
    /* 把机器码的值填到卡片上；换别的查询时恢复原样 */
    function fill(card, raw) {
      filled = card;
      card.was = card.cells.map(s => s.innerHTML);
      card.cells.forEach((s, k) => { const [hi, lo, label] = card.parts[k]; s.textContent = cut(raw, hi, lo).toString(2).padStart(hi - lo + 1, '0'); if (label) s.appendChild(h('small', { text: label })); });
      card.at.querySelector('.eg').appendChild(h('code', { class: 'got', text: `${raw.toString(16).padStart(2 * card.size, '0')} = ${text(card, raw, n => csrs.get(n))}` }));
    }
    function restore() {
      if (!filled) return;
      filled.cells.forEach((s, k) => { s.innerHTML = filled.was[k]; });
      filled.at.querySelector('.got').remove();
      filled = null;
    }
    /* 只留下 hits 里的东西和它们的标题；hits 是 null 时恢复整页 */
    function only(hits) {
      const y = scrollY, on = hits && new Set(hits), keep = on && new Set(hits.flatMap(i => [i.box, ...heads.get(i.box)]));                 // 位置要先记下：藏掉内容之后，浏览器会自己往上挪
      items.forEach(i => i.at.classList.toggle('ic-hide', !!on && !on.has(i)));
      flow.forEach(x => x.classList.toggle('ic-hide', !!on && !keep.has(x)));
      let last = '';
      rows.forEach(r => { const first = !!on && on.has(r) && r.title !== last; if (on && on.has(r)) last = r.title; r.at.classList.toggle('first', first); });
      page.classList.toggle('ic-find', !!on);
      const top = box.previousElementSibling.getBoundingClientRect().bottom + scrollY - 64;
      if (on) { if (back === null) back = y; if (scrollY > top) scrollTo({ top, behavior: 'instant' }); } else if (back !== null) { scrollTo({ top: back, behavior: 'instant' }); back = null; }
    }
    function go() {
      restore();
      const q = input.value.trim().toLowerCase().replace(/\s+/g, ' '), raw = codeOf(q), mine = items.filter(i => !kind || i.kind === kind);
      let hits = null, note = [];
      if (raw !== null) {
        const size = (raw & 3) === 3 ? 4 : 2, card = find(cards, raw), digits = raw.toString(16).padStart(2 * size, '0');
        const same = rows.filter(r => r.words.split(/\s+/).includes(digits));                   // 伪指令表、中断表里写着同一个数的行
        if (card) { fill(card, raw); note = [`最低两位是 ${cut(raw, 1, 0).toString(2).padStart(2, '0')}，所以是一条 ${8 * size} 位的指令。各个字段的值填在下面的卡片上。`]; } else if (raw === 0) note = ['全是 0 的机器码，规范特地规定为非法指令。在波形里看到它，多半是取到了没有写过程序的地方。']; else note = [`没有一条指令的编码是 ${q}。${size === 2 ? '它的最低两位不是 11，所以是按 16 位的压缩指令找的。' : ''}`];
        hits = [...card ? [card] : [], ...same];
      } else if (q) {
        const words = q.split(' '), within = list => list.filter(i => words.every(w => i.words.includes(w)));
        const named = list => words.length > 1 ? [] : list.filter(i => i.names.some(n => n.startsWith(q) || q.length > 1 && n.includes(q)));
        const all = within(mine), name = named(mine);
        hits = wide || !name.length ? [...new Set([...name, ...all])] : name;
        const rest = all.filter(i => !name.includes(i)).length;
        if (name.length && rest && !wide) note = [`说明里提到 ${q} 的还有 ${rest} 处。`, h('button', { type: 'button', text: '一起显示', onclick: () => { wide = true; go(); input.focus(); } })];
        if (!hits.length) {
          const n = kind ? within(items).length : 0;
          note = n ? [`这一类里没有，别处有 ${n} 处。`, h('button', { type: 'button', text: '看全部', onclick: () => { kind = ''; go(); input.focus(); } })] : ['没有找到，换一个词试试。'];
        }
      } else if (kind) hits = mine;
      only(hits);
      items.forEach(i => i.at.classList.toggle('hit', i === filled || !!q && i.names.includes(q)));
      said.replaceChildren(...note);
      count.textContent = hits ? `${hits.length} 处` : `共 ${cards.length} 条`;
      $$('button', chips).forEach(b => { const on = raw === null && b.getAttribute('data-k') === kind; b.className = on ? 'on' : ''; b.setAttribute('aria-pressed', on); });
      return hits;
    }
    // 点了一个指向本页的链接，而它的目标正藏着：先恢复整页，再让浏览器跳过去
    document.addEventListener('click', e => {
      const a = e.target.closest && e.target.closest('a[href^="#"]'), to = a && document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)));
      if (to && page.classList.contains('ic-find') && to.closest('.ic-hide')) { input.value = ''; kind = ''; back = null; go(); }
    }, true);
    go();
    const target = /^#[\w-]+$/.test(location.hash) && document.getElementById(location.hash.slice(1));
    if (target) target.scrollIntoView({ behavior: 'instant' });                       // 从别处链接过来：查询框画好之后再对准一次
    LAB.icards = { find: (q, k) => { input.value = q; kind = k || ''; wide = false; return (go() || items).map(i => i.names[0]); }, input };
  };
})();
