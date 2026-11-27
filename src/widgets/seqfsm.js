/* 序列检测器：一位一位地喂输入，在上面那张状态转移图上看状态怎么走。
   转移表来自 seq101.sv 的仿真（make seqtable）。 */
window.SVLAB_WIDGETS.seqfsm = function (el) {
  var h = window.SVLAB_H;
  var table = JSON.parse(document.getElementById('data-seqfsm').textContent);    // table[state][bit] = [next, hit]
  var svg = document.querySelector('#fig-c06_fsm svg');
  var state = 'IDLE', history = '', hits = 0, lastEdge = null;
  var hist = h('code'), stat = h('span');
  function paint() {
    if (svg) {
      Array.prototype.forEach.call(svg.querySelectorAll('.fsm-state'), function (g) { g.classList.toggle('on', g.getAttribute('data-state') === state); });
      Array.prototype.forEach.call(svg.querySelectorAll('.fsm-edge'), function (g) {
        var on = g.getAttribute('data-edge') === lastEdge;
        g.classList.toggle('on', on);
        g.querySelector('path').setAttribute('marker-end', on ? 'url(#ah-hot)' : 'url(#ah-ink)');
      });
    }
    hist.textContent = history || '（还没有输入）';
    stat.textContent = '当前状态 ' + state + '，hit = ' + table[state].hit + '，累计命中 ' + hits + ' 次';
  }
  function feed(bit) {
    var t = table[state][bit];
    lastEdge = state + ':' + bit;
    state = t[0]; history = (history + bit).slice(-28);
    if (t[1] === '1') hits++;
    paint();
  }
  el.appendChild(h('div', { class: 'wrow' }, [
    h('button', { type: 'button', class: 'b', text: '输入 0', onclick: function () { feed('0'); } }),
    h('button', { type: 'button', class: 'b', text: '输入 1', onclick: function () { feed('1'); } }),
    h('button', { type: 'button', class: 'b', text: '复位', onclick: function () { state = 'IDLE'; history = ''; hits = 0; lastEdge = null; paint(); } }),
    h('span', { class: 'hint', text: '状态和走过的箭头会在上面的状态图里亮起来' })
  ]));
  el.appendChild(h('div', { class: 'wrow' }, [h('span', { class: 'hint', text: '已输入：' }), hist]));
  el.appendChild(h('div', { class: 'wnote' }, [stat]));
  paint();
};
