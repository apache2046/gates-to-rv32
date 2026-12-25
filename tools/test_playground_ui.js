/* 在真实的 Chrome 里操作“RV32 实验台”和“RV32 指令卡”两页，核对界面自己的行为：按键、刷新、断点、报错的说明、练习、时空图、查询框。
   计算对不对由 test_playground.py 的其他几项核对；这里由 test_playground.py ui 调用，也可以单独运行：
     node tools/test_playground_ui.js [book/playground.html]
   不装任何库：通过 Chrome 的调试口（WebSocket，node 自带）发按键和鼠标。时间是真实的，所以“改完立刻运行”这类先后问题也试得出来。 */
'use strict';
const { spawn } = require('child_process'), fs = require('fs'), path = require('path');
const ROOT = path.join(__dirname, '..'), PAGE = path.resolve(process.argv[2] || path.join(ROOT, 'book', 'playground.html')), TMP = path.join(ROOT, 'build', 'playground');
const REF = fs.readdirSync(path.dirname(PAGE)).filter(f => /^[a-z0-9]+-rv32ref\.html$/.test(f)).map(f => path.join(path.dirname(PAGE), f))[0];
const CHROME = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium', '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].find(p => p && fs.existsSync(p));
const sleep = ms => new Promise(ok => setTimeout(ok, ms));
/* 等到页面里的条件成立，最多 15 秒。返回它最后的值：真有毛病时等到头也不成立 */
const until = async (b, condition) => { let r; for (let k = 0; k < 250; k++) { r = await b.js(condition); if (r) break; await sleep(60); } return r; };
const KEYS = { Enter: [13, '\r'], Tab: [9, ''], Escape: [27, ''], ArrowLeft: [37, ''], ArrowRight: [39, ''], ArrowUp: [38, ''], ArrowDown: [40, ''], End: [35, ''] };

// ───────────────────────── 浏览器 ─────────────────────────
async function launch(width, height) {
  if (!CHROME) throw new Error('找不到 Chrome 或 Chromium（可以用环境变量 CHROME 指定）');
  fs.mkdirSync(TMP, { recursive: true });
  const dir = fs.mkdtempSync(path.join(TMP, 'chrome-'));
  const proc = spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--hide-scrollbars', '--remote-debugging-port=0', `--user-data-dir=${dir}`, `--window-size=${width},${height}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const port = await new Promise((ok, bad) => {
    let s = '';
    proc.stderr.on('data', d => { s += d; const m = /DevTools listening on ws:\/\/[^:]+:(\d+)/.exec(s); if (m) ok(m[1]); });
    setTimeout(() => bad(new Error('Chrome 没有启动：' + s.slice(-400))), 30000).unref();
  });
  const pages = await (await fetch(`http://127.0.0.1:${port}/json`)).json(), ws = new WebSocket(pages.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
  let id = 0, onLoad = () => { };
  const waiting = new Map(), errors = [];
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id) { const [ok, bad] = waiting.get(m.id); waiting.delete(m.id); if (m.error) bad(new Error(m.error.message)); else ok(m.result); return; }
    if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception ? m.params.exceptionDetails.exception.description : m.params.exceptionDetails.text);
    if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error' && !/ERR_FILE_NOT_FOUND/.test(m.params.entry.text)) errors.push(m.params.entry.text);
    if (m.method === 'Page.loadEventFired') onLoad();
  };
  const send = (method, params = {}) => new Promise((ok, bad) => { waiting.set(++id, [ok, bad]); ws.send(JSON.stringify({ id, method, params })); });
  await send('Page.enable'); await send('Runtime.enable'); await send('Log.enable');
  await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
  const go = async (method, params) => { const l = new Promise(ok => { onLoad = ok; }); await send(method, params); await l; await sleep(200); };
  return {
    errors,
    async open(hash = '', page = PAGE) { await go('Page.navigate', { url: 'about:blank' }); await go('Page.navigate', { url: 'file://' + page + hash }); },
    async reload() { await go('Page.reload'); },
    async js(expression) {
      const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, userGesture: true });
      if (r.exceptionDetails) throw new Error((r.exceptionDetails.exception || {}).description || r.exceptionDetails.text);
      return r.result.value;
    },
    async key(key, { ctrl, shift } = {}) {
      const [code, text] = KEYS[key] || [/^[a-z0-9 ]$/i.test(key) ? key.toUpperCase().charCodeAt(0) : 0, key], modifiers = (ctrl ? 2 : 0) | (shift ? 8 : 0), t = ctrl ? '' : text;
      await send('Input.dispatchKeyEvent', { type: t ? 'keyDown' : 'rawKeyDown', key, windowsVirtualKeyCode: code, modifiers, text: t || undefined });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key, windowsVirtualKeyCode: code, modifiers });
    },
    async type(text) { await send('Input.insertText', { text }); },
    async click(selector) {                                                         // 指针下面真的是它，才按下去：页面可能还在滚动
      let x, y;
      for (let k = 0, there = false; !there; k++) {
        if (k === 40) throw new Error(`点不到 ${selector}`);
        [x, y] = await this.js(`(function(){var e=document.querySelector(${JSON.stringify(selector)});e.scrollIntoView({block:'center',behavior:'instant'});var r=e.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()`);
        await sleep(60);
        there = await this.js(`(function(){var e=document.querySelector(${JSON.stringify(selector)}),p=document.elementFromPoint(${x},${y});return !!p&&(e===p||e.contains(p)||p.contains(e))})()`);
      }
      for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
    },
    async close() { ws.close(); proc.kill(); await sleep(300); fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); }
  };
}

// ───────────────────────── 在页面里一口气做完的检查 ─────────────────────────
/* 这个函数整个送进页面里运行；返回 [[名字, true 或看到了什么], …] */
function inPage() {
  const P = LAB.play, S = P.state, { $, $$ } = LAB, out = [], D = JSON.parse($('#playground-data').textContent);
  const ta = $('.pg-ta'), say = () => $('.pg-say').textContent, x = n => S.m.sim.x[LAB.rv.tables().regs.get(n)] | 0, mine = t => P.open('mine', t);
  const button = (text, el) => $$('button', el || document).find(b => b.textContent.trim().startsWith(text));
  const t = (name, f) => { let r; try { r = f(); } catch (e) { r = e.stack.slice(0, 400); } out.push([name, r]); };
  const finish = () => { let n = 0; while (!(S.stop && S.stop[3]) && n++ < 100000) P.step(); return n; };

  t('每个示例都能打开、单步走到停机；没有一行被编辑器截掉', () => {
    const bad = [];
    for (const e of D.examples) {
      P.open(e.id);
      if (ta.scrollWidth - ta.clientWidth > 4) bad.push(`${e.id} 宽出 ${ta.scrollWidth - ta.clientWidth}`);
      if (e.id === 'echo') S.m.input([104, 105, 46]);
      finish();
      if (!/停机/.test(say())) bad.push(`${e.id}：${say()}`);
    }
    return bad.length ? bad : true;
  });
  t('练习的骨架和答案也放得下', () => {
    const bad = [], look = id => { const d = ta.scrollWidth - ta.clientWidth; if (d > 4) bad.push(`${id} ${d}`); };
    for (const e of D.tasks) { P.open('task-' + e.id); look(e.id); P.edit(e.sol); look(e.id + ' 答案'); P.edit(e.text); }
    return bad.length ? bad : true;
  });
  t('hazards 里写死的地址 60 就是 val 的地址', () => { P.open('hazards'); return S.where.get('val') === 60 || S.where.get('val'); });
  t('单步的讲解', () => { P.open('first'); P.step(); P.step(); P.step(); return /a0 = t0 \+ t1 = 3 \+ 4 = 7/.test(say()) || say(); });
  t('退一步：寄存器和讲解都回到上一条', () => { P.back(); return x('a0') === 0 && S.m.sim.count === 2 && /把常数 4 装进 t1/.test(say()) || [x('a0'), say()]; });
  t('退到头，按钮就灰了', () => { P.back(); P.back(); return S.m.sim.count === 0 && button('退一步').disabled || S.m.sim.count; });
  t('步过：整个 fib 调用一次做完', () => { P.open('fib'); P.step(); P.step(); P.over(); return x('a0') === 8 && S.lineOf.get(S.m.sim.pc) === 5 || [x('a0'), S.m.sim.pc]; });
  t('步过：不是调用时等于单步', () => { P.open('first'); P.over(); return S.m.sim.count === 1; });
  t('寄存器的五种格式', () => {
    mine('        li a0, 0x41424344\n        li a1, -2\n        ebreak\n'); finish();
    const got = ['hex', 'dec', 'uns', 'bin', 'chr'].map(k => { $(`[data-k="${k}"]`, $('[aria-label="寄存器的显示格式"]')).click(); return [10, 11].map(n => $$('.pg-regs button')[n].querySelector('span').textContent).join(' / '); });
    const want = ['41424344 / fffffffe', '1094861636 / −2', '1094861636 / 4294967294', '01000001 01000010 01000011 01000100 / 11111111 11111111 11111111 11111110', 'DCBA / ····'];
    return got.join('|') === want.join('|') || got;
  });
  t('汇编出错：按钮变灰，行上和下面都有说明，还有提示', () => {
    mine('        li a0，1\n        ebreak\n');
    const a = $('.pg-errs').textContent;
    return button('单步').disabled && /第 1 行/.test(a) && /全角/.test(a) && $$('.pg-hl .er').length === 1 && $$('.pg-gut .er').length === 1 || a;
  });
  t('打错一个字，页面的高度不变：流水线那一栏留着改动之前的图', () => {
    P.open('arraysum'); const high = () => document.documentElement.scrollHeight, a = high(), was = $('.pg-grid').innerHTML.length;
    P.edit(S.text.replace('add ', 'ad ')); P.view.show(null); const b = high(), old = $('.pg-pipe').classList.contains('old') && $('.pg-grid').innerHTML.length === was;
    P.edit(S.text.replace('ad ', 'add ')); P.step();
    return old && Math.abs(a - b) < 60 && !$('.pg-pipe').classList.contains('old') || [a, b, old];
  });
  t('改对以后马上能运行', () => { mine('        li a0, 1\n        ebreak\n'); finish(); return x('a0') === 1; });
  t('忘了 ebreak：说清楚', () => { mine('        li a0, 1\n        .data\n        .word 0xffffffff\n'); finish(); return /忘了写 ebreak/.test(say()) || say(); });
  t('访存越界：说出行号和地址，停在出错之前', () => { mine('        li t0, 0x20000\n        lw a0, 4(t0)\n        ebreak\n'); finish(); return /第 2 行.*0x00020004/.test(say()) && x('t0') === 0x20000 && S.m.sim.count === 1 || say(); });
  t('没设 sp 就用栈', () => { mine('        addi sp, sp, -16\n        sw ra, 12(sp)\n        ebreak\n'); finish(); return /第 2 行.*0xfffffffc/.test(say()) || say(); });
  t('没有 handler 的 ecall，在地址 0 上也说得对', () => { mine('        ecall\n        ebreak\n'); finish(); return /异常 11.*mtvec/.test(say()) || say(); });
  t('存储器窗口：标号、sp + 8、写错的地址、栈上存着谁', () => {
    P.open('call'); for (let k = 0; k < 9; k++) P.step();
    const box = $('.pg-memtool input'), see = v => { box.value = v; button('看').click(); return S.mem.at; };
    if (!/存着 ra/.test($('.pg-mem').textContent)) return $('.pg-mem').textContent;
    const a = see('far'), b = see('sp + 8'); see('nope');
    return a === 24 && b === 0xfff8 && /hot/.test(box.style.borderColor) || [a, b, box.style.borderColor];
  });
  t('字节视图', () => { P.open('strlen'); return $$('.pg-mem .by').length === 13 * 8 && /RV32/.test($('.pg-mem').textContent) || $('.pg-mem').textContent.slice(0, 200); });
  t('串口：输入进得去，输出看得见，退一步还能收回去', () => {
    P.open('echo'); $('.pg-in input').value = 'ok.'; button('发送').click(); finish();
    const a = $('.pg-con').textContent; let n = 0;
    while ($('.pg-con').textContent === 'OK.' && n++ < 20) P.back();
    return a === 'OK.' && $('.pg-con').textContent === 'OK' || [a, $('.pg-con').textContent];
  });
  t('CSR 表', () => { P.open('trap'); for (let k = 0; k < 6; k++) P.step(); return /异常 11/.test($('.pg-csr').textContent) || $('.pg-csr').textContent; });
  t('练习：骨架不通过，参考答案通过，表里打勾', () => {
    const bad = [];
    for (const e of D.tasks) {
      P.open('task-' + e.id); P.judge(); if (S.passed.has(e.id)) bad.push(e.id + ' 骨架通过了');
      P.edit(e.sol); P.judge(); if (!S.passed.has(e.id)) bad.push(e.id + ' 答案没通过');
      if (!/已通过/.test($(`[data-pass="${e.id}"]`).textContent)) bad.push(e.id + ' 没打勾');
    }
    return bad.length ? bad : true;
  });
  t('用出错的那组数据单步，再换回来', () => {
    const at = () => S.m.sim.dv.getInt32(S.where.get('x'), true);
    P.open('task-larger', D.tasks.find(e => e.id === 'larger').text.replace('# 从这里往下写', 'bgeu a0, a1, done\n mv a0, a1\ndone:')); P.judge();
    button('用这组数据单步').click(); const a = at(), p = LAB.play.view.state.p.dv.getInt32(S.where.get('x'), true); finish(); const got = x('a0');
    button('换回程序里写的数据').click();
    return a === -5 && p === -5 && got === -5 && at() === 3 || [a, p, got, at()];
  });
  t('练习里写的东西留着，重新打开还在', () => { P.open('first'); P.open('task-line'); return /slli/.test(ta.value) || ta.value; });
  t('流水线：关掉一个开关，算错的寄存器和书里说的一样', () => {
    const want = { forward: 'a0=101 a1=102 a2=103 a3=201', stall: 'a3=61', flush: 'a4=3' }, bad = [];
    P.open('hazards');
    for (const k of Object.keys(want)) {
      P.view.flip(k);
      const got = P.view.state.j.regs.map(r => LAB.rv.tables().abi[r[0]] + '=' + r[1]).join(' ');
      if (got !== want[k]) bad.push(k + ' ' + got);
      P.view.flip(k);
    }
    return bad.length ? bad : P.view.state.j.regs.length === 0;
  });
  t('流水线：每一格都说得出话', () => {
    const bad = [];
    for (const id of ['hazards', 'call', 'bubble', 'fib', 'trap', 'puthex']) {
      P.open(id);
      for (const k of [null, 'forward', 'bypass', 'stall', 'flush']) {
        if (k) P.view.flip(k);
        for (const q of P.view.state.p.rows.slice(0, 60)) for (const c of Object.keys(q.at)) { P.view.pick(q.id, +c); const s = $('.pg-under').textContent; if (/undefined|NaN|null|\[object/.test(s)) bad.push([id, k, q.id, c, s.slice(0, 200)]); }
        if (k) P.view.flip(k);
      }
    }
    return bad.length ? bad.slice(0, 3) : true;
  });
  t('流水线：账本加起来是总周期数，开头那一项正好是 4', () => {
    const bad = [];
    for (const e of D.examples) {
      P.open(e.id);
      const p = P.view.state.p, n = $$('.pg-under > div:last-child table')[0];
      if (!n || p.end !== 'halt') continue;
      const [insns, stalls, flush, rest] = $$('td.r', n).map(c => +c.textContent);
      if (insns !== p.insns || insns + stalls + flush + rest !== p.t || rest !== 4) bad.push([e.id, insns, stalls, flush, rest, p.t]);
    }
    return bad.length ? bad : true;
  });
  t('平台地图：能运行，流水线那一栏说明为什么空着', () => {
    mine('        li a0, 1\n        li t0, 0x100000\n        li t1, 0x5555\n        sw t1, 0(t0)\n');
    const m = $$('.pg-bar select')[1], to = v => { m.value = v; m.dispatchEvent(new Event('change')); };
    to('platform'); finish();
    const r = /停机/.test(say()) && /小机器/.test($('.pg-pipe').textContent) && S.m.sim.base === 0x80000000;
    to('small');
    return r || say();
  });
  return out;
}

// ───────────────────────── 要真实的按键、时间、刷新的检查 ─────────────────────────
const SAY = "document.querySelector('.pg-say').textContent", COUNT = 'LAB.play.state.m.sim.count', TA = "document.querySelector('.pg-ta')";
const speed = v => `(function(){var s=document.querySelector('.pg-bar input[type=range]');s.value=${v};s.dispatchEvent(new Event('input'))})()`;
const LIVE = [
  ['键盘：S 单步两次，B 退一步，0 复位，R 运行到停机', async b => {
    const seen = [];
    await b.js("LAB.play.open('first');document.activeElement.blur()");
    for (const k of ['s', 's', 'b', '0']) { await b.key(k); seen.push(await b.js(COUNT)); }
    await b.key('r'); await until(b, COUNT + '===5&&!LAB.play.state.running'); seen.push(await b.js(COUNT));
    return seen.join() === '1,2,1,0,5' || seen;
  }],
  ['在编辑器里敲字，s 只是一个字母', async b => {
    await b.js("LAB.play.open('mine','        li a0, 1\\n        ebreak\\n')"); await b.click('.pg-ta'); await b.key('End', { ctrl: true });
    const before = await b.js(COUNT);
    for (const c of '# s') await b.key(c);
    await sleep(400);
    return await b.js(COUNT) === before && /# s/.test(await b.js(TA + '.value')) || await b.js(TA + '.value');
  }],
  ['Tab 对齐到第 8 列，回车自动缩进，Shift + Tab 退回', async b => {
    await b.js(`LAB.play.open('mine','x');${TA}.focus();${TA}.select()`);
    await b.type('a:'); await b.key('Tab'); await b.type('li'); await b.key('Tab'); await b.type('a0, 5'); await b.key('Enter'); await b.type('ebreak');
    const t = await b.js(TA + '.value');
    await b.key('Tab', { shift: true });
    const u = await b.js(TA + '.value');
    return t === 'a:      li    a0, 5\n        ebreak' && u === 'a:      li    a0, 5\nebreak' || [t, u];
  }],
  ['Ctrl + Enter 运行，Shift + Enter 单步，程序不变', async b => {
    await b.js(`LAB.play.open('first');${TA}.focus()`); const text = await b.js(TA + '.value');
    await b.key('Enter', { shift: true }); const one = await b.js(COUNT); await b.key('Enter', { ctrl: true }); await until(b, COUNT + '===5');
    return one === 1 && await b.js(COUNT) === 5 && await b.js(TA + '.value') === text || [one, await b.js(COUNT)];
  }],
  ['先 Esc 再 Tab，焦点离开编辑器', async b => { await b.js(`${TA}.focus()`); const t = await b.js(TA + '.value'); await b.key('Escape'); await b.key('Tab'); return await b.js(`document.activeElement !== ${TA}`) && await b.js(TA + '.value') === t; }],
  ['改完立刻运行：半路上没有被重新装载', async b => {
    await b.js(`LAB.play.open('fib');${speed(6)};LAB.play.edit(${TA}.value.replace('a0, 6','a0, 12'));LAB.play.run()`); await until(b, `/^停机/.test(${SAY})`);
    return /停机.*a0 = 144/.test(await b.js(SAY)) || await b.js(SAY);
  }],
  ['改完立刻换程序，改动没有丢', async b => { await b.js("LAB.play.open('task-line');LAB.play.edit(LAB.play.state.text+'# 我改过\\n');LAB.play.open('first');LAB.play.open('task-line')"); return /我改过/.test(await b.js(TA + '.value')) || await b.js(TA + '.value'); }],
  ['改完立刻刷新，改动没有丢', async b => { await b.js(`LAB.play.open('arraysum');LAB.play.edit(LAB.play.state.text+'# 刷新前\\n')`); await b.reload(); return await b.js('LAB.play.state.id') === 'arraysum' && /刷新前/.test(await b.js(TA + '.value')) || await b.js(TA + '.value'); }],
  ['断点：停在那一行，再运行走一圈', async b => {
    await b.js(`LAB.play.open('arraysum');${speed(6)}`); await b.click('.pg-gut .g[data-l="6"]'); await b.js('LAB.play.run()'); await until(b, '!LAB.play.state.running');
    const a = await b.js(COUNT), s = await b.js(SAY); await b.js('LAB.play.run()'); await until(b, '!LAB.play.state.running');
    return await b.js(COUNT) - a === 4 && /断点.*第 6 行/.test(s) || [a, await b.js(COUNT), s];
  }],
  ['死循环全速运行：页面照样有反应，能暂停，退一步也快', async b => {
    let why;
    for (let k = 0; k < 3; k++) {                                                      // 量的是真实时间：别的程序正忙时会偶尔超出，真有毛病则次次超出
      await b.js(`LAB.play.open('mine','here:   addi a0, a0, 1\\n        j here\\n');${speed(6)};document.activeElement.blur();window.gaps=[];window.last=performance.now();(function f(){var t=performance.now();gaps.push(t-last);last=t;window.raf=requestAnimationFrame(f)})();LAB.play.run()`);
      await sleep(1500); const gap = await b.js('cancelAnimationFrame(raf),Math.max.apply(null,gaps.slice(2))'), n = await b.js(COUNT);
      await b.key('r'); await sleep(100);
      const stop = await b.js(COUNT); await sleep(300);
      const still = !(await b.js('LAB.play.state.running')) && await b.js(COUNT) === stop, ms = await b.js('(function(){var t=performance.now();LAB.play.back();return performance.now()-t})()');
      b.note = `一秒半执行 ${n} 条，两帧之间最长 ${gap.toFixed(0)} ms，退一步 ${ms.toFixed(0)} ms`;
      why = still && n > 100000 && gap < 250 && ms < 500 && await b.js(COUNT) === stop - 1 || [still, n, gap, ms];
      if (why === true) break;
    }
    return why;
  }],
  ['复制链接：打开它就是同一份程序', async b => {
    await b.js("LAB.play.open('mine','# 中文注释 ✓\\n        li a0, 7\\n        ebreak\\n');window.got='';navigator.clipboard.writeText=function(t){window.got=t;return Promise.resolve()}");
    await b.js("LAB.$$('button').find(function(x){return x.textContent==='复制链接'}).click()"); const link = await b.js('got');
    await b.js("LAB.play.open('first')"); await b.open(link.slice(link.indexOf('#')));
    return await b.js(TA + '.value') === '# 中文注释 ✓\n        li a0, 7\n        ebreak\n' || [link, await b.js(TA + '.value')];
  }],
  ['坏掉的链接：不报错，照常打开', async b => { await b.open('#code=%%%'); return typeof await b.js('LAB.play.state.id') === 'string'; }],
  ['#ex= 和 #task= 打开指定的程序', async b => { await b.open('#ex=fib'); const a = await b.js('LAB.play.state.id'); await b.open('#task=gcd'); return a === 'fib' && await b.js('LAB.play.state.id') === 'task-gcd' || a; }],
  ['页面下面表里的“打开”：装进来，并且滚回工具条', async b => { const y = "document.querySelector('.pg-bar').getBoundingClientRect().top"; await b.click('[data-play="mul"]'); return await until(b, `LAB.play.state.id==='mul'&&${y}>=0&&${y}<300`) || await b.js(y); }],
  ['时空图：方向键移动选中的格子，说明跟着变', async b => {
    const h4 = "document.querySelector('.pg-under h4').textContent";
    await b.js("LAB.play.open('hazards');document.querySelector('.pg-grid').focus();LAB.play.view.pick(1,1)"); const a = await b.js(h4);
    await b.key('ArrowRight'); const c = await b.js(h4); await b.key('ArrowDown'); const d = await b.js(h4);
    return /第 1 个周期，IF/.test(a) && /第 2 个周期，ID/.test(c) && /第 2 个周期，IF/.test(d) || [a, c, d];
  }],
  ['目录按钮：点开、再点收起', async b => {
    const x = "document.querySelector('.side').getBoundingClientRect().left", a = await b.js(x);
    await b.click('#menu-btn'); const c = await until(b, x + '===0'); await b.click('#menu-btn');
    return a < 0 && c && await until(b, x + '<0') || [a, c, await b.js(x)];
  }],
  ['下一条指令旁边的链接，指着指令卡那一页上真有的卡片', async b => {
    const ids = new Set([...(REF ? fs.readFileSync(REF, 'utf8') : '').matchAll(/id="(i-[^"]+)"/g)].map(m => m[1])), bad = [];
    const text = '.option rvc\n lw a0, 0(sp)\n amoadd.w.aqrl a0, a1, (a2)\n lr.w a0, (a1)\n fence.tso\n pause\n fence.i\n csrrwi a0, mscratch, 1\n mv a0, a1\n addi sp, sp, -32\n mret\n';
    await b.js(`LAB.play.open('mine',${JSON.stringify(text)})`);
    for (const pc of await b.js('LAB.play.state.asm.listing.filter(function(r){return r.kind!=="data"}).map(function(r){return r.addr})')) {
      const link = await b.js(`(function(){LAB.play.state.m.sim.pc=${pc};LAB.play.paint();var a=document.querySelector('.pg-next a');return a?a.getAttribute('href'):''})()`);
      if (!ids.has(link.split('#')[1]) || !REF.endsWith(link.split('#')[0])) bad.push([pc, link]);
    }
    return bad.length ? bad : true;
  }],
  ['32 个寄存器用方向键走', async b => { await b.js("LAB.play.open('first');document.querySelector('.pg-regs button.pick').focus()"); await b.key('ArrowDown'); await b.key('ArrowRight'); return await b.js('LAB.play.state.pick') === 27 || await b.js('LAB.play.state.pick'); }]
];

// ───────────────────────── 《RV32 指令卡》的查询框 ─────────────────────────
const BOX = "document.querySelector('.icf').getBoundingClientRect().bottom", GOT = "(document.querySelector('.got')||{}).textContent";
const typed = async (b, text) => { await b.js("LAB.icards.input.focus({preventScroll:true});LAB.icards.input.select()"); await b.type(text); };
const REFERENCE = [
  ['贴进机器码：卡片紧跟在查询框下面，字段填好了', async b => {
    await b.js("scrollTo(0,9000)"); await typed(b, '0xfe62eae3');
    const gap = await b.js(`document.querySelector('.ic.hit').getBoundingClientRect().top - ${BOX}`), got = await b.js(GOT), bar = await b.js("LAB.$$('.ic.hit .bar span').map(function(s){return s.firstChild.textContent}).join(' ')");
    return got === 'fe62eae3 = bltu t0, t1, . - 12' && bar === '1111111 00110 00101 110 10101 1100011' && gap > 0 && gap < 160 || [got, bar, gap];
  }],
  ['清空：卡片恢复原样，回到原来看的地方', async b => {
    await b.js("LAB.icards.find('');window.whole=document.querySelector('.page').innerHTML;scrollTo({top:9000,behavior:'instant'})");
    await typed(b, '0xfe62eae3'); await typed(b, 'ret'); const high = await b.js('document.documentElement.scrollHeight'); await b.key('Escape');
    const same = await b.js("document.querySelector('.page').innerHTML.replace(/ class=\"\"/g,'')===whole.replace(/ class=\"\"/g,'')"), y = await b.js('scrollY');
    return same && Math.abs(y - 9000) < 40 && high < 3000 || [same, y, high];                  // 敲字时浏览器自己会挪几个像素，把光标露出来
  }],
  ['每个名字都查得到自己，并且标了出来', b => b.js(`(function(){var bad=[],names=LAB.icards.find('');names.forEach(function(n){var r=LAB.icards.find(n);if(r.indexOf(n)<0||!LAB.$$('.hit').length)bad.push(n)});LAB.icards.find('');return bad.length?bad:names.length>200||names.length})()`)],
  ['把每张卡片的例子贴进去，认出来的就是它', b => b.js(`(function(){var bad=[],num=function(s){return s.replace(/0x[0-9a-f]+/g,function(x){return parseInt(x,16)})};
    LAB.$$('.ic').forEach(function(c){var e=c.querySelectorAll('.eg code'),hex=e[1].textContent;LAB.icards.find('0x'+hex);var g=c.querySelector('.got');if(!g||num(g.textContent.split(' = ')[1])!==num(e[0].textContent))bad.push([e[0].textContent,g&&g.textContent])});
    LAB.icards.find('');return bad.length?bad:true})()`)],
  ['名字优先；说明里提到的，点一下才一起显示', async b => {
    await typed(b, 'addi'); const a = await b.js("LAB.$$('.ic:not(.ic-hide)').map(function(c){return c.id}).join()"); await b.click('.icf .no button'); const n = await b.js("LAB.$$('.ic:not(.ic-hide)').length");
    return a === 'i-addi,i-c-addi4spn,i-c-addi,i-c-addi16sp' && n > 8 || [a, n];
  }],
  ['这一类里没有，就说别处有多少', async b => {
    await b.click('.icf [data-k="m"]'); await typed(b, 'mtvec'); const s = await b.js("document.querySelector('.icf .no').textContent"); await b.click('.icf .no button');
    return /这一类里没有，别处有 \d+ 处/.test(s) && await b.js("LAB.$$('.icc tr:not(.ic-hide) td:nth-child(2)').map(function(c){return c.textContent}).join()") === 'mtvec' || s;
  }],
  ['伪指令的行带着自己的类名', async b => { await typed(b, 'ret'); return await b.js("LAB.$$('.icp tbody tr:not(.ic-hide)').map(function(r){return r.cells[0].innerText+':'+r.cells[1].innerText}).join('|')") === '跳转和调用:ret|CSR 和计数器:rdinstret a0|:rdinstreth a0' || await b.js("LAB.$$('.icp tbody tr:not(.ic-hide)').map(function(r){return r.cells[0].innerText+':'+r.cells[1].innerText}).join('|')"); }],
  ['点目录里的链接：藏着的那一节回来了，标题没有被查询框挡住', async b => {
    const top = "document.querySelector('#load').getBoundingClientRect().top";
    await typed(b, 'ret'); await b.click('.rail a[href="#load"]');
    return await until(b, `${top}>${BOX}&&${top}<${BOX}+200`) && await b.js("LAB.$$('.ic-hide').length") === 0 || [await b.js(top), await b.js(BOX)];
  }],
  ['从别的页面链接到一张卡片', async b => { const top = "document.querySelector('#i-rev8').getBoundingClientRect().top"; await b.open('#i-rev8', REF); return await until(b, `${top}>${BOX}&&${top}<700`) || [await b.js(top), await b.js(BOX)]; }]
];

(async () => {
  const b = await launch(1440, 1000);
  let failed = 0, total = 0;
  const report = (name, r) => {
    if (r === true && b.errors.length) r = '页面报错：' + b.errors.join(' | ').slice(0, 400);
    b.errors.length = 0;
    total++; failed += r !== true;
    console.log((r === true ? 'ok    ' : 'FAIL  ') + name + (r === true ? b.note ? `（${b.note}）` : '' : '：' + JSON.stringify(r).slice(0, 600)));
    b.note = '';
  };
  try {
    await b.open();
    for (const [name, r] of await b.js(`(${inPage})()`)) report(name, r);
    const live = async list => { for (const [name, f] of list) { let r; try { r = await f(b); } catch (e) { r = String(e.stack || e).slice(0, 400); } report(name, r); } };
    await live(LIVE);
    if (REF) { await b.open('', REF); await live(REFERENCE); } else report('《RV32 指令卡》还没有构建', '先运行 tools/book/build.py rv32ref');
  } finally { await b.close(); }
  console.log(failed ? `FAIL  ${total} 项里有 ${failed} 项不对` : `PASS  ${total} 项`);
  process.exit(failed ? 1 : 0);
})().catch(e => { console.log('FAIL  ' + e.message); process.exit(1); });
