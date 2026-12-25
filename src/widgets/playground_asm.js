/* 实验台的汇编器：tools/rvasm.py 和 tools/rv_rvc.py 的 JavaScript 版。同一份源代码，两边得到同样的字节、同样的报错。
   指令表、伪指令表、CSR 编号这些数据不抄在这里：构建页面时由 src/gens/playground.py 从那两个 Python 文件导出，用 RV.load(表) 装进来。
   两边是否一致由 tools/test_playground.py 核对。这个文件不碰页面，node 里也能运行。
     RV.assemble(源代码, {base, compress}) → {ok: true, base, bytes, symbols, listing} 或 {ok: false, errors: [{line, msg}, …]} */
(function () {
  'use strict';
  const LAB = window.LAB = window.LAB || {}, RV = LAB.rv = LAB.rv || {};
  let T = null;                                    // 从 Python 导出的表，见 load()

  RV.load = function (tables) {
    T = {
      abi: tables.abi, regs: new Map(Object.entries(tables.regs)), csrs: new Map(Object.entries(tables.csrs)),
      opcodes: new Map(Object.entries(tables.opcodes)), arity: tables.arity, pseudo: new Map(Object.entries(tables.pseudo)),
      pcrel: new Set(tables.pcrel), insnOpcodes: new Map(Object.entries(tables.insnOpcodes)),
      dataSizes: new Map(Object.entries(tables.dataSizes)), ignored: new Set(tables.ignored),
      nonzeroImm: new Set(tables.rvcNonzeroImm), nonzeroReg: tables.rvcNonzeroReg
    };
    T.pseudoNames = new Set([...T.pseudo.keys()].map(k => k.split('/')[0]).concat('li'));
    T.rvc = tables.rvc.trim().split('\n').map(line => new RvcRow(line));
    T.rvcByName = new Map(T.rvc.map(row => [row.name, row]));
    // 固定位多的先比：c.addi16sp 先于 c.lui，c.nop 先于 c.addi……（稳定排序，和 Python 的 sorted 一样）
    T.rvcByDetail = T.rvc.slice().sort((a, b) => popcount(b.mask) - popcount(a.mask));
    if (RV.loadSim) RV.loadSim(tables);
    return RV;
  };
  function popcount(v) { let n = 0; for (; v; v &= v - 1) n++; return n; }

  // ───────────────────────── 报错 ─────────────────────────
  class AsmError extends Error { constructor(msg, line) { super(msg); this.line = line || 0; } }
  function fail(msg) { throw new AsmError(msg); }

  /* 和 Python 的 difflib.get_close_matches(word, known, 1, 0.7) 选中同一个词 */
  function similar(a, b) {
    const at = new Map();
    for (let j = 0; j < b.length; j++) { if (!at.has(b[j])) at.set(b[j], []); at.get(b[j]).push(j); }
    function same(alo, ahi, blo, bhi) {             // 最长的公共子串，再往两边递归
      let bi = alo, bj = blo, best = 0, len = new Map();
      for (let i = alo; i < ahi; i++) {
        const next = new Map();
        for (const j of at.get(a[i]) || []) {
          if (j < blo) continue;
          if (j >= bhi) break;
          const k = (len.get(j - 1) || 0) + 1;
          next.set(j, k);
          if (k > best) { bi = i - k + 1; bj = j - k + 1; best = k; }
        }
        len = next;
      }
      return best ? best + same(alo, bi, blo, bj) + same(bi + best, ahi, bj + best, bhi) : 0;
    }
    return a.length + b.length ? 2 * same(0, a.length, 0, b.length) / (a.length + b.length) : 1;
  }
  function didYouMean(word, known) {
    let best = null, score = 0;
    for (const k of new Set(known)) {
      const r = similar(k, word);
      if (r >= 0.7 && (best === null || r > score || r === score && k > best)) { best = k; score = r; }
    }
    return best === null ? '' : `，是不是 ${best}？`;
  }

  // ───────────────────────── 六种指令格式 ─────────────────────────
  const u32 = v => v >>> 0, bits = (v, hi, lo) => (v >>> lo) & (2 ** (hi - lo + 1) - 1);
  const encR = (op, rd, f3, rs1, rs2, f7) => u32(f7 << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | rd << 7 | op);
  const encI = (op, rd, f3, rs1, imm) => u32(bits(imm, 11, 0) << 20 | rs1 << 15 | f3 << 12 | rd << 7 | op);
  const encS = (op, f3, rs1, rs2, imm) => u32(bits(imm, 11, 5) << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | bits(imm, 4, 0) << 7 | op);
  const encB = (op, f3, rs1, rs2, imm) => u32(bits(imm, 12, 12) << 31 | bits(imm, 10, 5) << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | bits(imm, 4, 1) << 8 | bits(imm, 11, 11) << 7 | op);
  const encU = (op, rd, imm20) => u32(bits(imm20, 19, 0) << 12 | rd << 7 | op);
  const encJ = (op, rd, imm) => u32(bits(imm, 20, 20) << 31 | bits(imm, 10, 1) << 21 | bits(imm, 11, 11) << 20 | bits(imm, 19, 12) << 12 | rd << 7 | op);

  // ───────────────────────── 压缩指令：rv_rvc.py 的那张表 ─────────────────────────
  class RvcRow {
    constructor(line) {
      const [name, layout, operands, like] = line.split(';').map(s => s.trim());
      const [target, ...regs] = like.split(/\s+/);
      Object.assign(this, { name, layout, operands, like: target, regs, mask: 0, match: 0, fields: new Map(), imm: [], pieces: [], signed: / imm\[/.test(layout) });
      let at = 16;
      for (const piece of layout.split(/\s+/)) {
        const top = at - 1;
        if (/^[01]+$/.test(piece)) {
          at -= piece.length;
          this.mask |= ((1 << piece.length) - 1) << at;
          this.match |= parseInt(piece, 2) << at;
        } else if (piece.includes('[')) {
          for (const part of piece.slice(piece.indexOf('[') + 1, -1).split('|')) {
            const [hi, lo] = part.split(':');
            for (let bit = +hi; bit >= +(lo || hi); bit--) this.imm.push([--at, bit]);
          }
        } else {
          const width = piece.includes("'") ? 3 : 5;
          at -= width;
          this.fields.set(piece.replace(/'/g, '').split('/')[0], [at, width]);
        }
        this.pieces.push([top, at, piece]);
      }
      this.signBit = Math.max(0, ...this.imm.map(p => p[1]));
    }
    limits() {
      const step = 1 << (this.imm.length ? Math.min(...this.imm.map(p => p[1])) : 0), top = 2 ** this.signBit;
      return this.signed ? [-top, top - step, step] : [0, 2 * top - step, step];
    }
    decode(c) {
      const reg = {};
      for (const [k, [at, w]] of this.fields) reg[k] = (c >> at & (1 << w) - 1) + (w === 3 ? 8 : 0);
      let imm = 0;
      for (const [at, bit] of this.imm) imm += (c >> at & 1) * 2 ** bit;
      if (this.signed && imm >= 2 ** this.signBit) imm -= 2 * 2 ** this.signBit;
      if (T.nonzeroImm.has(this.name) && imm === 0 || reg[T.nonzeroReg[this.name]] === 0) return null;
      const [rd, rs1, rs2] = this.regs.map(r => /^\d+$/.test(r) ? +r : reg[r]);
      return { name: this.name, like: this.like, rd, rs1, rs2, imm, operands: this.operands };
    }
    encode(rd, rs1, rs2, imm) {
      const want = { rd, rs1, rs2 };
      let c = this.match;
      for (const [k, [at, w]] of this.fields) {
        const r = want[k] - (w === 3 ? 8 : 0);
        if (!(0 <= r && r < 1 << w)) return null;
        c |= r << at;
      }
      for (const [at, bit] of this.imm) c |= (imm >> bit & 1) << at;
      const got = RV.expand16(c);                     // 译回来核对：放不下的、碰上保留编码的，都在这里现形
      return got && got.name === this.name && got.rd === rd && got.rs1 === rs1 && got.rs2 === rs2 && got.imm === imm ? c : null;
    }
  }
  /* 译码一条 16 位指令；保留的、RV64 才有的、浮点的返回 null */
  RV.expand16 = function (c) {
    for (const row of T.rvcByDetail) if ((c & row.mask) === row.match) return row.decode(c);
    return null;
  };
  RV.rvcRow = name => T.rvcByName.get(name);
  function compress(name, rd, rs1, rs2, imm) {
    if (name === 'addi' && imm === 0 && rd && rs1) { name = 'add'; rs2 = rs1; rs1 = 0; }
    if (['add', 'and', 'or', 'xor'].includes(name) && rs2 === rd && rd !== rs1 && rs1) [rs1, rs2] = [rs2, rs1];
    const hint = rd === 0 && ['addi', 'lui', 'slli', 'srli', 'srai', 'add'].includes(name) && !(name === 'addi' && rs1 === 0 && imm === 0);
    if (hint || ['slli', 'srli', 'srai'].includes(name) && imm === 0) return null;
    for (const row of T.rvc) {
      if (row.like !== name) continue;
      const c = row.encode(rd, rs1, rs2, imm);
      if (c !== null) return c;
    }
    return null;
  }

  // ───────────────────────── 表达式（用 BigInt，和 Python 的整数一样不会溢出） ─────────────────────────
  const W = '[\\p{L}\\p{N}_.$]';
  const TOKEN = new RegExp('\\s*(?:(\\p{Nd}+[bf])(?!' + W + ')|(0[xX][0-9a-fA-F]+|0[bB][01]+|\\p{Nd}+)(?!' + W + ")|('(?:\\\\.|[^\\\\])'?)|(%[A-Za-z_][\\p{L}\\p{N}_]*)|([A-Za-z_.$]" + W +
    '*)|(<<|>>|[-+*/%&|^~()]))', 'uy');
  const TOKEN_KIND = ['local', 'num', 'char', 'reloc', 'sym', 'op'];
  const ESCAPES = { n: 10, t: 9, r: 13, 0: 0, '\\': 92, "'": 39, '"': 34 };
  const hasEscape = c => Object.prototype.hasOwnProperty.call(ESCAPES, c);
  /* 别的文字里的数字（全角的１、阿拉伯文的 ٣……），Python 也当数字认。Unicode 里它们总是十个一组连着排 */
  const isDigit = n => /\p{Nd}/u.test(String.fromCodePoint(n));
  const plainDigits = s => s.replace(/\p{Nd}/gu, c => { const n = c.codePointAt(0); let k = 0; while (isDigit(n - k - 1)) k++; return String(k % 10); });
  function check(value, lo, hi, what) {
    if (!(value >= lo && value <= hi)) fail(`${what || '立即数'} ${value} 超出范围 [${lo}, ${hi}]`);
    return Number(value);
  }
  function div(a, b) { if (b === 0n) fail('除数为 0'); return a / b; }
  const shift = b => BigInt(check(b, 0, 63, '移位位数'));
  const BINARY = {                                   // GNU as 的优先级：* / % << >> 最紧，| & ^ 其次，+ - 最松
    '*': [3, (a, b) => a * b], '/': [3, div], '%': [3, (a, b) => a - div(a, b) * b], '<<': [3, (a, b) => a << shift(b)], '>>': [3, (a, b) => a >> shift(b)],
    '|': [2, (a, b) => a | b], '&': [2, (a, b) => a & b], '^': [2, (a, b) => a ^ b], '+': [1, (a, b) => a + b], '-': [1, (a, b) => a - b]
  };
  function hiLo(value) {
    const v = Number(BigInt.asUintN(32, value)), lo = ((v & 0xFFF) ^ 0x800) - 0x800;
    return [((v - lo) >>> 12) & 0xFFFFF, lo];
  }
  function evaluate(source, lookup) {
    const text = source.trim(), toks = [];
    for (let pos = 0; pos < text.length; pos = TOKEN.lastIndex) {
      TOKEN.lastIndex = pos;
      const m = TOKEN.exec(text);
      if (!m) fail(`无法解析的表达式 '${text}'`);
      const k = m.findIndex((g, i) => i > 0 && g !== undefined);
      toks.push([TOKEN_KIND[k - 1], m[k]]);
    }
    toks.push(['end', '']);
    let at = 0;
    function take(expected) {
      const t = toks[at];
      if (expected && t[1] !== expected) fail(`表达式 '${text}' 中缺少 '${expected}'`);
      at++;
      return t;
    }
    function primary() {
      const [kind, tok] = take();
      if (kind === 'op' && (tok === '-' || tok === '~' || tok === '+')) { const v = primary(); return tok === '-' ? -v : tok === '~' ? ~v : v; }
      if (tok === '(') { const v = binary(1); take(')'); return v; }
      if (kind === 'reloc') {
        if (tok !== '%hi' && tok !== '%lo') fail(`不支持 ${tok}，只支持 %hi 和 %lo`);
        take('(');
        const [hi, lo] = hiLo(binary(1));
        take(')');
        return BigInt(tok === '%hi' ? hi : lo);
      }
      if (kind === 'num') {
        if (/^0[0-7]+$/.test(tok)) return BigInt('0o' + tok);
        const d = plainDigits(tok);
        return /^0\d+$/.test(d) && (tok[0] === '0' || /[1-9]/.test(d)) ? fail(`非法的八进制数 ${tok}`) : BigInt(d);
      }
      if (kind === 'char') {
        const cs = Array.from(tok);
        if (cs[1] !== '\\') return BigInt(cs[1].codePointAt(0));
        return hasEscape(cs[2]) ? BigInt(ESCAPES[cs[2]]) : fail(`不支持的转义 \\${cs[2]}`);
      }
      if (kind === 'sym' || kind === 'local') return lookup(tok);
      return fail(`表达式 '${text}' 不完整`);
    }
    function binary(least) {
      let value = primary();
      while (toks[at][0] === 'op' && (BINARY[toks[at][1]] || [0])[0] >= least) { const [prec, f] = BINARY[take()[1]]; value = f(value, binary(prec + 1)); }
      return value;
    }
    const value = binary(1);
    if (toks[at][0] !== 'end') fail(`无法解析的表达式 '${text}'`);
    return value;
  }

  // ───────────────────────── 一行源代码 ─────────────────────────
  const LABEL = new RegExp('^([A-Za-z_.$]' + W + '*|\\p{Nd}+)\\s*:', 'u'), SYMBOL = new RegExp('^[A-Za-z_.$]' + W + '*$', 'u');
  /* 字符串、字符常量之外的字符：f(下标, 字符)，返回 true 就停下。cs 是按字符切开的数组 */
  function codeChars(cs, f) {
    for (let i = 0; i < cs.length; i++) {
      if (cs[i] === '"') { for (i++; i < cs.length && cs[i] !== '"'; i++) if (cs[i] === '\\') i++; }
      else if (cs[i] === "'") { i += cs[i + 1] === '\\' ? 2 : 1; if (cs[i + 1] === "'") i++; }
      else if (f(i, cs[i])) return;
    }
  }
  function stripComment(line) {
    const cs = Array.from(line);
    let end = cs.length;
    codeChars(cs, (i, c) => { if (c === '#' || c === '/' && cs[i + 1] === '/') { end = i; return true; } return false; });
    return cs.slice(0, end).join('');
  }
  function splitOperands(text) {
    if (!text.trim()) return [];
    const cs = Array.from(text), parts = [];
    let depth = 0, start = 0;
    codeChars(cs, (i, c) => {
      if (c === '(') depth++; else if (c === ')') depth--;
      else if (c === ',' && depth === 0) { parts.push(cs.slice(start, i).join('').trim()); start = i + 1; }
      return false;
    });
    parts.push(cs.slice(start).join('').trim());
    return parts;
  }
  function splitStatement(line) {
    const m = /^(\S+)(?:\s+([^]*))?$/.exec(line);
    return [m[1].toLowerCase(), splitOperands(m[2] || '')];
  }
  const utf8 = new TextEncoder();
  function parseString(arg) {
    const m = /^"((?:[^"\\]|\\.)*)"$/.exec(arg);
    if (!m) fail(`需要用双引号括起的字符串，而不是 ${arg}`);
    const out = [];
    for (const [, esc, ch] of m[1].matchAll(/\\([0-7]{1,3}|.)|([^\\])/gsu)) {
      if (ch) out.push(...utf8.encode(ch));
      else if (/^[0-7]/.test(esc)) out.push(check(parseInt(esc, 8), 0, 255, '八进制转义'));
      else if (hasEscape(esc)) out.push(ESCAPES[esc]);
      else fail(`不支持的转义 \\${esc}`);
    }
    return out;
  }
  function pack(value, size) {
    if (!(value >= -(1n << BigInt(8 * size - 1)) && value < 1n << BigInt(8 * size))) fail(`数值 ${value} 超出 ${size} 字节的范围`);
    let v = BigInt.asUintN(8 * size, value);
    const out = [];
    for (let i = 0; i < size; i++, v >>= 8n) out.push(Number(v & 255n));
    return out;
  }
  const little = (code, size) => Array.from({ length: size }, (_, i) => Math.floor(code / 2 ** (8 * i)) & 255);
  /* .text 里的填充，和 GNU as 一样：先用 0x00 凑到偶数，再用一个 c.nop 凑到 4 的倍数，其余是 nop */
  function codeFill(n) {
    const out = n % 2 ? [0] : [];
    if (n % 4 >= 2) out.push(1, 0);
    for (let i = 0; i < n >> 2; i++) out.push(0x13, 0, 0, 0);
    return out;
  }
  const alignUp = (v, a) => Math.ceil(v / a) * a;
  const hex = (v, n) => v.toString(16).padStart(n, '0');
  const same32 = v => hex(BigInt.asUintN(32, v), 8);

  // ───────────────────────── 操作数 ─────────────────────────
  function reg(name) {
    if (!T.regs.has(name)) {
      fail(`无效的寄存器 '${name}'` + (T.regs.has(name.toLowerCase()) ? '，寄存器名要小写' : /^x\p{Nd}+$/u.test(name) ? '，寄存器只有 x0 – x31' : didYouMean(name, T.abi)));
    }
    return T.regs.get(name);
  }
  function mem(operand) {
    const m = /^(.*)\(\s*([^()\s]+)\s*\)$/u.exec(operand);
    if (!m) fail(`需要 offset(寄存器) 形式的操作数，而不是 '${operand}'`);
    return [m[1].trim() || '0', m[2]];
  }
  function bareMem(operand, ev) {
    const [offset, base] = mem(operand);
    if (ev(offset) !== 0n) fail('原子指令的地址不能带偏移，应写成 (寄存器)');
    return reg(base);
  }
  function csr(operand, ev) {
    if (T.csrs.has(operand)) return T.csrs.get(operand);
    let number;
    try { number = ev(operand); } catch (e) {
      if (!(e instanceof AsmError)) throw e;
      fail(`未知的 CSR '${operand}'${didYouMean(operand, T.csrs.keys())}`);
    }
    return check(number, 0, 0xFFF, 'CSR 编号');
  }
  function fenceSet(operand) {
    if (operand === '0') return 0;
    if (!operand || !/^i?o?r?w?$/.test(operand)) fail(`fence 的操作数应是按 iorw 顺序的字母组合，而不是 '${operand}'`);
    return Array.from(operand).reduce((s, c) => s + (8 >> 'iorw'.indexOf(c)), 0);
  }
  function pcOffset(target, pc, reach, align) {
    if (target % BigInt(align) !== 0n) fail(`跳转目标 0x${same32(target)} 不是 ${align} 字节对齐的`);
    return check(BigInt.asIntN(32, target - BigInt(pc)), -reach, reach - 2, '跳转偏移');
  }

  /* 真指令的操作数 → [rd, rs1, rs2, imm]；用不到的是 0 */
  function parse(mn, ops, pc, ev, align) {
    const [syntax, , , f7] = T.opcodes.get(mn);
    if (ops.length !== T.arity[syntax]) fail(`${mn} 需要 ${T.arity[syntax]} 个操作数，这里有 ${ops.length} 个`);
    switch (syntax) {
      case 'R': return [reg(ops[0]), reg(ops[1]), reg(ops[2]), 0];
      case 'I': return [reg(ops[0]), reg(ops[1]), 0, check(ev(ops[2]), -2048, 2047)];
      case 'SH': return [reg(ops[0]), reg(ops[1]), 0, check(ev(ops[2]), 0, 31, '移位量')];
      case 'L': { const [offset, base] = mem(ops[1]); return [reg(ops[0]), reg(base), 0, check(ev(offset), -2048, 2047)]; }
      case 'S': { const [offset, base] = mem(ops[1]); const rs1 = reg(base); return [0, rs1, reg(ops[0]), check(ev(offset), -2048, 2047)]; }
      case 'B': return [0, reg(ops[0]), reg(ops[1]), pcOffset(ev(ops[2]), pc, 1 << 12, align)];
      case 'U': return [reg(ops[0]), 0, 0, check(ev(ops[1]), 0, 0xFFFFF)];
      case 'J': return [reg(ops[0]), 0, 0, pcOffset(ev(ops[1]), pc, 1 << 20, align)];
      case 'LR': return [reg(ops[0]), bareMem(ops[1], ev), 0, 0];
      case 'AMO': { const rd = reg(ops[0]), base = bareMem(ops[2], ev); return [rd, base, reg(ops[1]), 0]; }
      case 'CSR': { const rd = reg(ops[0]), rs1 = reg(ops[2]); return [rd, rs1, 0, csr(ops[1], ev)]; }
      case 'CSRI': { const rd = reg(ops[0]), z = check(ev(ops[2]), 0, 31); return [rd, z, 0, csr(ops[1], ev)]; }
      case 'FENCE': return [0, 0, 0, fenceSet(ops[0]) << 4 | fenceSet(ops[1])];
      default: return [0, 0, 0, f7];
    }
  }
  function encode(mn, [rd, rs1, rs2, imm]) {
    const [syntax, op, f3, f7] = T.opcodes.get(mn);
    switch (syntax) {
      case 'R': case 'LR': case 'AMO': return encR(op, rd, f3, rs1, rs2, f7);
      case 'S': return encS(op, f3, rs1, rs2, imm);
      case 'B': return encB(op, f3, rs1, rs2, imm);
      case 'U': return encU(op, rd, imm);
      case 'J': return encJ(op, rd, imm);
      default: return encI(op, rd, f3, rs1, syntax === 'SH' ? f7 << 5 | imm : imm);
    }
  }
  function compressed(mn, [rd, rs1, rs2, imm]) {
    return compress(mn, rd, rs1, rs2, mn === 'ebreak' ? 0 : mn === 'lui' ? imm << 12 | 0 : imm);
  }

  /* c.addi 这类明写的压缩指令 → 16 位机器码 */
  function encodeC(mn, ops, pc, ev) {
    const row = T.rvcByName.get(mn), wanted = row.operands ? row.operands.split(',').map(w => w.trim()) : [], got = {};
    if (mn === 'c.nop' && !ops.length) ops = ['0'];
    if (ops.length !== wanted.length) fail(`${mn} 需要 ${wanted.length} 个操作数，这里有 ${ops.length} 个`);
    let imm = 0n;
    wanted.forEach((want, k) => {
      let op = ops[k];
      if (want.endsWith(')')) { const [offset, base] = mem(op); imm = ev(offset); want = want.slice(4, -1); op = base; }
      if (want === 'imm') imm = ev(op);
      else if (want === 'hi20') imm = BigInt(check(ev(op), 0, 0xFFFFF) << 12 | 0);
      else if (want === 'target') imm = BigInt(pcOffset(ev(op), pc, 1 << 20, 2));
      else if (want === 'sp') { if (reg(op) !== 2) fail(`${mn} 的这个操作数只能是 sp，而不是 ${op}`); }
      else {
        got[want] = reg(op);
        const field = row.fields.get(want);
        if (field && field[1] === 3 && !(got[want] >= 8 && got[want] < 16)) fail(`${mn} 只能用 x8 – x15（s0 s1 a0 – a5），而不是 ${op}`);
      }
    });
    const [rd, rs1, rs2] = row.regs.map(r => /^\d+$/.test(r) ? +r : got[r]);
    const small = imm >= -0x80000000n && imm <= 0x7FFFFFFFn, code = small ? row.encode(rd, rs1, rs2, Number(imm)) : null;
    if (code !== null) return code;
    const [lo, hi, step] = row.limits(), nz = T.nonzeroImm.has(mn);
    if (row.imm.length && !(imm >= lo && imm <= hi && imm % BigInt(step) === 0n && (imm !== 0n || !nz))) {
      const scale = mn === 'c.lui' ? 4096 : 1;
      fail(`${mn} 的${wanted[wanted.length - 1] === 'target' ? '跳转偏移' : '立即数'} ${imm / BigInt(scale)} 不行：必须在 [${Math.floor(lo / scale)}, ${Math.floor(hi / scale)}] 之间` +
        (Math.floor(step / scale) > 1 ? `，是 ${step} 的倍数` : '') + (nz ? '，不能是 0' : ''));
    }
    return fail(`${mn} 不能用这些寄存器（${ops.join(', ')}）`);
  }

  // ---- .insn：自己写的指令
  function insnFormat(ops) {
    if (!ops.length || !ops[0]) fail('.insn 后面要写格式和字段，或者直接写机器码');
    let head = ops[0].split(/\s+/)[0].toLowerCase();
    head = head === 'sb' ? 'b' : head === 'uj' ? 'j' : head;
    return ['r', 'i', 's', 'b', 'u', 'j'].includes(head) ? head : '';
  }
  function encodeInsn(ops, pc, ev, align) {
    const kind = insnFormat(ops);
    if (!kind) {
      const code = ev(ops[ops.length - 1]), wide = (code & 3n) === 3n, size = ops.length === 2 ? ev(ops[0]) : wide ? 4n : 2n;
      if (ops.length > 2 || size !== 2n && size !== 4n || wide !== (size === 4n)) fail('.insn 的机器码：最低两位是 11 的占 4 字节，否则占 2 字节');
      return [check(code, 0, 2 ** (8 * Number(size)) - 1, '机器码'), Number(size)];
    }
    const sp = ops[0].indexOf(' '), head = sp < 0 ? ops[0] : ops[0].slice(0, sp), f = [sp < 0 ? '' : ops[0].slice(sp + 1).trim(), ...ops.slice(1)];
    const need = { r: 6, i: 4, s: 4, b: 5, u: 3, j: 3 }[kind];
    if (f.length !== need && !(kind === 'i' && f.length === 5)) fail(`.insn ${head} 需要 ${need} 个字段，这里有 ${f.length} 个`);
    const op = T.insnOpcodes.has(f[0]) ? T.insnOpcodes.get(f[0]) : check(ev(f[0]), 0, 127, 'opcode');
    if ((op & 3) !== 3) fail(`opcode 0x${op.toString(16)} 的最低两位必须是 11`);
    const f3 = kind === 'u' || kind === 'j' ? 0 : check(ev(f[1]), 0, 7, 'funct3');
    if (kind === 'r') { const rd = reg(f[3]), a = reg(f[4]), b = reg(f[5]); return [encR(op, rd, f3, a, b, check(ev(f[2]), 0, 127, 'funct7')), 4]; }
    if (kind === 'i') { const [offset, base] = f.length === 5 ? [f[4], f[3]] : mem(f[3]), rd = reg(f[2]), a = reg(base); return [encI(op, rd, f3, a, check(ev(offset), -2048, 2047)), 4]; }
    if (kind === 's') { const [offset, base] = mem(f[3]), a = reg(base), b = reg(f[2]); return [encS(op, f3, a, b, check(ev(offset), -2048, 2047)), 4]; }
    if (kind === 'b') { const a = reg(f[2]), b = reg(f[3]); return [encB(op, f3, a, b, pcOffset(ev(f[4]), pc, 1 << 12, align)), 4]; }
    if (kind === 'u') { const rd = reg(f[1]); return [encU(op, rd, check(ev(f[2]), 0, 0xFFFFF)), 4]; }
    const rd = reg(f[1]);
    return [encJ(op, rd, pcOffset(ev(f[2]), pc, 1 << 20, align)), 4];
  }

  /* 一条语句 → 真指令 [[助记符, 操作数], …] */
  function expand(op, args, pc, ev, align) {
    let hi = 0, lo = 0, forms;
    const key = op + '/' + args.length;
    if (op === 'li' && args.length === 2) {
      const value = ev(args[1]);
      if (!(value >= -0x80000000n && value < 0x100000000n)) fail(`li 的值 ${value} 超出 32 位范围`);
      [hi, lo] = hiLo(value);
      forms = hi === 0 ? ['addi {0}, x0, {lo}'] : lo === 0 && reg(args[0]) ? ['lui {0}, {hi}'] : ['lui {0}, {hi}', 'addi {0}, {0}, {lo}'];
    } else if (T.pseudo.has(key)) {
      forms = T.pseudo.get(key);
      if (T.pcrel.has(op)) {
        const target = ev(args[args.length - 1]);
        if (op === 'la' && reg(args[0]) === 0) fail('la 的目标寄存器不能是 x0（GNU as 同样拒绝）');
        if (op !== 'la' && target % BigInt(align) !== 0n) fail(`跳转目标 0x${same32(target)} 不是 ${align} 字节对齐的`);
        [hi, lo] = hiLo(target - BigInt(pc));
      }
    } else if (T.opcodes.has(op)) return [[op, args]];
    else if (T.pseudoNames.has(op)) fail(`${op} 的操作数个数不对（这里有 ${args.length} 个）`);
    else fail(`未知的指令 '${op}'${didYouMean(op, [...T.opcodes.keys(), ...T.pseudoNames, ...T.rvcByName.keys()])}`);
    return forms.map(form => {
      const sp = form.indexOf(' '), fill = s => s.replace(/\{(\w+)\}/g, (_, k) => k === 'hi' ? hi : k === 'lo' ? lo : args[+k]);
      return [sp < 0 ? form : form.slice(0, sp), (sp < 0 ? '' : form.slice(sp + 1)).split(', ').map(fill)];
    });
  }

  // ───────────────────────── 汇编器：扫描、定地址、编码 ─────────────────────────
  const MAX_FILL = 1 << 24, MAX_ERRORS = 20;
  class Report extends Error { constructor(errors) { super('汇编出错'); this.errors = errors; } }

  class Assembler {
    constructor(base, compress) {
      if (base % 4 || !(base >= 0 && base < 2 ** 32)) fail(`--base 0x${base.toString(16)} 必须是 4 的倍数，且在 32 位地址范围内`);
      Object.assign(this, { base, section: 'text', stmts: { text: [], data: [] }, labels: new Map(), locals: new Map(), consts: new Map(), deferred: [],
        rvc: compress, savedOptions: [], align: compress ? 2 : 4, textAlign: compress ? 2 : 4, errors: [] });
    }
    guarded(line, action) {
      try { action(); } catch (e) {
        if (!(e instanceof AsmError)) throw e;
        this.errors.push({ line: e.line || line, msg: e.message });
        if (this.errors.length >= MAX_ERRORS) this.report();
      }
    }
    report() { if (this.errors.length) throw new Report(this.errors); }

    // ---- 第一遍：逐行读
    scan(text) {
      const lines = text.split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/);
      if (lines[lines.length - 1] === '') lines.pop();
      lines.forEach((raw, k) => this.guarded(k + 1, () => this.scanLine(k + 1, raw)));
      this.report();
    }
    scanLine(lineno, raw) {
      let line = stripComment(raw).trim(), m;
      this.line = lineno; this.source = raw.trim();
      while ((m = LABEL.exec(line))) {
        const here = [this.section, this.stmts[this.section].length], name = m[1];
        if (/^\p{Nd}+$/u.test(name)) { if (!this.locals.has(name)) this.locals.set(name, []); this.locals.get(name).push([lineno, ...here]); }
        else { this.newName(name); this.labels.set(name, here); }
        line = line.slice(m[0].length).trim();
      }
      if (!line) return;
      const [op, args] = splitStatement(line);
      if (op.startsWith('.')) this.directive(op, args);
      else if (T.rvcByName.has(op)) { this.align = 2; this.add('c', op, args, [2]); }
      else if (op === 'c.unimp' || op === 'unimp' && this.rvc) { this.align = 2; this.add('raw', op, ['2', '0'], [2]); }
      else {
        const ev = op === 'li' ? e => this.const(e, '；装入地址请用 la') : () => 0n, parts = expand(op, args, 0, ev, 1);
        const keep = !this.rvc || (op === 'jal' || op === 'jalr') && args.length > 1;
        this.add('insn', op, args, parts.map(([mn, ops]) => keep || !this.mayCompress(op, mn, ops) ? 4 : 2));
      }
    }
    mayCompress(op, mn, ops) {
      if (T.pcrel.has(op) || ops.some(o => o.includes('%hi') || o.includes('%lo'))) return false;
      const syntax = T.opcodes.get(mn)[0];
      try { return compressed(mn, parse(mn, syntax === 'B' || syntax === 'J' ? [...ops.slice(0, -1), '0'] : ops, 0, e => this.const(e), 1)) !== null; } catch (e) {
        if (!(e instanceof AsmError)) throw e;
        return false;
      }
    }
    add(kind, op, args, sizes, more) {
      this.stmts[this.section].push(Object.assign({ line: this.line, source: this.source, section: this.section, kind, op, args, sizes, rvc: this.rvc, payload: [], number: 0, offset: 0 }, more));
    }
    newName(name) { if (this.labels.has(name) || this.consts.has(name) || this.deferred.some(d => d[1] === name)) fail(`符号 '${name}' 重复定义`); }
    const(expr, hint) {
      return evaluate(expr, name => {
        if (!this.consts.has(name)) fail(`此处需要常量，而 '${name}' 不是此前用 .equ 定义的常量${hint || ''}`);
        return this.consts.get(name);
      });
    }
    directive(op, args) {
      if (op === '.text' || op === '.data') this.section = op.slice(1);
      else if (op === '.section') this.section = args.length && args[0].startsWith('.text') ? 'text' : 'data';
      else if (op === '.option') this.option(args);
      else if (op === '.equ' || op === '.set') {
        if (args.length !== 2 || !SYMBOL.test(args[0])) fail(`${op} 的格式是：${op} 名字, 表达式`);
        this.newName(args[0]);
        try { this.consts.set(args[0], this.const(args[1])); } catch (e) {       // 用到了标号：等地址定下来再算
          if (!(e instanceof AsmError)) throw e;
          this.deferred.push([this.line, args[0], args[1], this.section, this.stmts[this.section].length]);
        }
      } else if (T.dataSizes.has(op)) this.add('data', op, args, [T.dataSizes.get(op) * args.length]);
      else if (op === '.ascii' || op === '.asciz' || op === '.string') {
        const payload = args.flatMap(a => op === '.ascii' ? parseString(a) : [...parseString(a), 0]);
        this.add('bytes', op, args, [payload.length], { payload });
      } else if (op === '.insn') {
        const size = insnFormat(args) ? 4 : encodeInsn(args, 0, e => this.const(e), 1)[1];
        if (size === 2) this.align = 2;
        this.add('raw', op, args, [size]);
      } else if (['.zero', '.space', '.org', '.align', '.balign'].includes(op)) {
        if (args.length !== 1) fail(`${op} 只接受一个参数`);
        const n = this.const(args[0]);
        if (op === '.zero' || op === '.space') { const size = check(n, 0, MAX_FILL, `${op} 的填充长度`); this.add('fill', op, args, [size]); }
        else if (op === '.org') this.add('org', op, args, [0], { number: check(n, 0, MAX_FILL, '.org 的位置') });
        else {
          if (op === '.balign' && (n <= 0n || (n & (n - 1n)) !== 0n || n > 65536n)) fail(`.balign 的参数 ${n} 必须是 2 的幂（最大 65536）`);
          this.add('align', op, args, [0], { number: op === '.align' ? 1 << check(n, 0, 16, '.align 的指数') : Number(n) });
        }
      } else if (!T.ignored.has(op)) {
        fail(`未知的汇编指示符 '${op}'` + didYouMean(op, [...T.dataSizes.keys(), ...T.ignored, '.text', '.data', '.section', '.asciz', '.align', '.equ', '.zero']));
      }
    }
    option(args) {
      const what = args.length ? args[0].toLowerCase() : '';
      if (what === 'push') this.savedOptions.push(this.rvc);
      else if (what === 'pop') { if (!this.savedOptions.length) fail('.option pop 前面没有对应的 push'); this.rvc = this.savedOptions.pop(); }
      else if (what === 'rvc' || what === 'norvc') { this.rvc = what === 'rvc'; if (this.rvc) this.align = 2; }
    }

    // ---- 定地址：先假设能压缩的都压缩了，跳得太远的改回 4 字节，直到不再变化
    layout() {
      for (;;) {
        const end = {}, widest = {};
        for (const section of ['text', 'data']) {
          let at = 0;
          widest[section] = section === 'text' ? this.textAlign : 4;
          for (const st of this.stmts[section]) {
            if (st.kind === 'align') { st.sizes = [alignUp(at, st.number) - at]; widest[section] = Math.max(widest[section], st.number); }
            else if (st.kind === 'org') {
              if (st.number < at) throw new AsmError(`.org 0x${st.number.toString(16)} 不能向回移动（当前偏移 0x${at.toString(16)}）`, st.line);
              st.sizes = [st.number - at];
            }
            st.offset = at;
            st.size = st.sizes.reduce((a, b) => a + b, 0);
            at += st.size;
          }
          end[section] = at;
        }
        this.textUsed = end.text; this.dataUsed = end.data;
        this.textEnd = alignUp(end.text, widest.text);
        this.start = { text: this.base, data: alignUp(this.base + this.textEnd, widest.data) };
        this.symbols = new Map([...this.labels].map(([n, where]) => [n, BigInt(this.address(...where))]));
        for (const [n, v] of this.consts) this.symbols.set(n, v);
        for (const [line, name, expr, section, index] of this.deferred) this.guarded(line, () => this.symbols.set(name, evaluate(expr, this.lookupAt(line, this.address(section, index)))));
        this.report();
        let grown = false;
        for (const st of [...this.stmts.text, ...this.stmts.data]) grown = this.grow(st) || grown;
        if (!grown) return;
      }
    }
    address(section, index) {
      const stmts = this.stmts[section], last = stmts[stmts.length - 1];
      return this.start[section] + (index < stmts.length ? stmts[index].offset : last ? last.offset + last.size : 0);
    }
    grow(st) {
      if (st.kind !== 'insn' || !st.sizes.includes(2)) return false;
      const pc = this.start[st.section] + st.offset, ev = this.evaluator(st, pc);
      try {
        const [mn, ops] = st.sizes.length === 1 ? expand(st.op, st.args, pc, ev, 2)[0] : ['', []];
        if (!mn || !['B', 'J'].includes(T.opcodes.get(mn)[0]) || compressed(mn, parse(mn, ops, pc, ev, 2)) !== null) return false;
      } catch (e) { if (!(e instanceof AsmError)) throw e; }
      st.sizes = [4];
      return true;
    }
    evaluator(st, addr) { const lookup = this.lookupAt(st.line, addr); return expr => evaluate(expr, lookup); }
    lookupAt(line, addr) {
      return name => {
        if (name === '.') return BigInt(addr);
        if (/^\p{Nd}/u.test(name)) {                    // 1b：前面（含本行）最近的 1；1f：后面最近的
          const back = name.endsWith('b'), hits = (this.locals.get(name.slice(0, -1)) || []).filter(([n]) => (n <= line) === back);
          if (!hits.length) fail(`找不到局部标号 ${name}`);
          const [, section, index] = back ? hits[hits.length - 1] : hits[0];
          return BigInt(this.address(section, index));
        }
        if (!this.symbols.has(name)) fail(`未定义的符号 '${name}'${didYouMean(name, this.symbols.keys())}`);
        return this.symbols.get(name);
      };
    }

    // ---- 第二遍：编码
    emit() {
      const end = this.dataUsed ? this.start.data + this.dataUsed : this.base + this.textEnd;
      if (end > 2 ** 32) fail('映像超出 32 位地址空间');
      this.image = new Uint8Array(alignUp(end - this.base, 4));
      this.image.set(codeFill(this.textEnd - this.textUsed), this.textUsed);
      this.listing = [];
      const all = [...this.stmts.text, ...this.stmts.data].sort((a, b) => a.line - b.line);
      for (const st of all) this.guarded(st.line, () => this.emitOne(st));
      this.report();
      const symbols = [...this.symbols].sort((a, b) => a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : a[0] < b[0] ? -1 : 1);
      return { ok: true, base: this.base, bytes: this.image, symbols, labels: [...this.labels.keys()], listing: this.listing, textEnd: this.base + this.textUsed, dataStart: this.start.data };
    }
    emitOne(st) {
      let addr = this.start[st.section] + st.offset, codes = [], payload;            // codes：[机器码, 字节数, 写法]
      const ev = this.evaluator(st, addr);
      if (['insn', 'c', 'raw'].includes(st.kind)) {
        if (addr % this.align) fail(`指令地址 0x${hex(addr, 8)} 不是 ${this.align} 字节对齐的（数据后面要加 .align 2）`);
        if (st.kind === 'c') codes = [[encodeC(st.op, st.args, addr, ev), 2, st.source]];
        else if (st.kind === 'raw') codes = [[...encodeInsn(st.args, addr, ev, this.align), st.source]];
        else {
          let pc = addr;
          expand(st.op, st.args, addr, ev, this.align).forEach(([mn, ops], k) => {
            const f = parse(mn, ops, pc, ev, this.align), size = st.sizes[k];
            codes.push([size === 2 ? compressed(mn, f) : encode(mn, f), size, `${mn} ${ops.join(', ')}`]);
            pc += size;
          });
        }
        payload = codes.flatMap(([code, size]) => little(code, size));
      } else if (st.kind === 'data') payload = st.args.flatMap(a => pack(ev(a), T.dataSizes.get(st.op)));
      else if (st.kind === 'align' && st.section === 'text') payload = codeFill(st.size);
      else payload = st.payload.length ? st.payload : new Array(st.size).fill(0);
      if (payload.length) this.image.set(payload, addr - this.base);     // 空语句可能落在映像末尾之后
      const kind = codes.length ? 'insn' : 'data';
      if (!codes.length) {                                    // 数据：每行最多 4 字节；填充只列一行
        const step = ['fill', 'align', 'org'].includes(st.kind) ? Math.max(payload.length, 1) : 4;
        for (let k = 0; k < payload.length; k += step) codes.push([payload.slice(k, k + 4).reduce((v, b, i) => v + b * 2 ** (8 * i), 0), step, '']);
      }
      codes.forEach(([code, size, text], k) => { this.listing.push({ addr, code, size, line: st.line, kind, source: k === 0 ? st.source : text, text }); addr += size; });
    }
  }

  RV.assemble = function (text, opt) {
    opt = opt || {};
    try {
      const asm = new Assembler(opt.base || 0, !!opt.compress);
      asm.scan(text);
      asm.layout();
      return asm.emit();
    } catch (e) {
      if (e instanceof Report) return { ok: false, errors: e.errors };
      if (e instanceof AsmError) return { ok: false, errors: [{ line: e.line, msg: e.message }] };
      throw e;
    }
  };
  RV.didYouMean = didYouMean;
  RV.evaluate = evaluate;                            // 界面的地址框也用它：标号、sp + 8、0x100 都能写
  RV.hex = hex;
  RV.tables = () => T;
})();
