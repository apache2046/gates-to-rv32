// 三维图：分步骤的图可以一步一步翻；点“转动”，换成同一个模型的可转动版本（WebGL2，没有用任何第三方库）。
// 模型是 tools/blend/render.py 从 Blender 导出的：长方体只存六个数，别的存三角形，坐标 16 位，压缩后放在 img/3d/<名字>.m3d.js 里，点了才载入。
// 画法：拖动时一盏灯加一张阴影贴图；停下来以后，每一帧换一个光的方向再画一遍，把几十遍平均起来，就有了软的影子和角落里的暗处。
(function () {
  'use strict';
  // ───────── 4 × 4 矩阵，按列存 ─────────
  function mul(a, b) {
    var o = new Float32Array(16);
    for (var c = 0; c < 4; c++) for (var r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    return o;
  }
  function persp(f, asp, n, z) { return new Float32Array([f / asp, 0, 0, 0, 0, f, 0, 0, 0, 0, (z + n) / (n - z), -1, 0, 0, 2 * z * n / (n - z), 0]); }
  function ortho(r, n, z) { return new Float32Array([1 / r, 0, 0, 0, 0, 1 / r, 0, 0, 0, 0, 2 / (n - z), 0, 0, 0, (z + n) / (n - z), 1]); }
  function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
  function norm(a) { var l = Math.sqrt(dot(a, a)) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }
  function look(eye, at, up) {
    var z = norm(sub(eye, at)), x = norm(cross(up, z)), y = cross(z, x);
    return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]);
  }

  // ───────── 着色器 ─────────
  var VS = '#version 300 es\nlayout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in vec3 a; layout(location=3) in vec3 b;\n' +
    'uniform mat4 vp; uniform vec3 off, mid; uniform float isbox; out vec3 wp, wn;\n' +
    'void main() { vec3 q = isbox > .5 ? a + (b - a) * p : p; wp = q - mid + off; wn = n; gl_Position = vp * vec4(wp, 1.); }';
  var ENV = 'vec3 env(vec3 d) { float z = d.z * .5 + .5, v = mix(.16, .34, smoothstep(0., .44, z)); v = mix(v, .86, smoothstep(.45, .52, z)); v = mix(v, .52, smoothstep(.53, .64, z)); v = mix(v, .98, smoothstep(.66, 1., z)); return vec3(v, v * 1.02, v * 1.06); }\n';
  var FS = '#version 300 es\nprecision highp float; precision highp sampler2DShadow; in vec3 wp, wn; out vec4 o;\n' +
    'uniform vec3 color, eye, ld; uniform float metal, rough, alpha, lp, sky, fast, gap; uniform sampler2DShadow sm; uniform mat4 lvp;\n' + ENV +
    'void main() {\n' +
    '  vec3 N = normalize(wn), V = normalize(eye - wp); if (dot(N, V) < 0.) N = -N;\n' +
    '  vec4 s = lvp * vec4(wp + N * .0022 * gap, 1.); vec3 q = s.xyz * .5 + .5; float nl = max(dot(N, ld), 0.), vis = nl > 0. ? texture(sm, vec3(q.xy, q.z - .0006 * gap)) : 0.;\n' +
    '  vec3 H = normalize(ld + V); float nh = max(dot(N, H), 0.), vh = max(dot(V, H), 0.), nv = max(dot(N, V), .02), r = max(rough, .16), a = r * r, d = nh * nh * (a * a - 1.) + 1., D = a * a / (3.1416 * d * d);\n' +
    '  vec3 F0 = mix(vec3(.035), color, metal), F = F0 + (1. - F0) * pow(1. - vh, 5.), Fe = F0 + (1. - F0) * pow(1. - nv, 5.) * (1. - rough * .8);\n' +
    '  vec3 base = color * (1. - metal);\n' +
    '  vec3 c = (base / 3.1416 + D * F * .25) * lp * nl * vis;\n' +
    '  c += base * sky * (.55 + .45 * N.z) * fast + base * (.10 + .17 * max(dot(N, V), 0.));\n' +                                      // 拖动时：天光用一个式子代替
    '  c += env(reflect(-V, N)) * Fe * mix(1., .35 + .65 * vis, .5) * (metal > .3 ? .95 : .7);\n' +
    '  o = vec4(c * alpha, alpha); }';
  var FLOOR = '#version 300 es\nprecision highp float; precision highp sampler2DShadow; in vec3 wp, wn; out vec4 o;\n' +
    'uniform vec3 ld; uniform float share, reach; uniform sampler2DShadow sm; uniform mat4 lvp;\n' +
    'void main() { vec4 s = lvp * vec4(wp, 1.); vec3 q = s.xyz * .5 + .5; float vis = texture(sm, vec3(q.xy, q.z - .0008));\n' +
    '  float f = 1. - smoothstep(.55, 1., length(wp.xy) / reach); o = vec4(0., 0., 0., (1. - vis) * share * f); }';
  var DEPTH = '#version 300 es\nprecision mediump float; void main() {}';
  var QUAD = '#version 300 es\nlayout(location=0) in vec3 p; out vec2 uv; void main() { uv = p.xy; gl_Position = vec4(p.xy * 2. - 1., 0., 1.); }';
  var MIX = '#version 300 es\nprecision highp float; in vec2 uv; out vec4 o; uniform sampler2D old, now; uniform float k; void main() { o = mix(texture(old, uv), texture(now, uv), k); }';
  var SHOW = '#version 300 es\nprecision highp float; in vec2 uv; out vec4 o; uniform sampler2D now;\n' +
    'vec3 srgb(vec3 c) { return mix(12.92 * c, 1.055 * pow(c, vec3(1. / 2.4)) - .055, step(.0031308, c)); }\n' +
    'void main() { vec4 t = texture(now, uv); vec3 c = t.a > .001 ? t.rgb / t.a : vec3(0.); float m = max(c.r, max(c.g, c.b)); if (m > .76) { float n = 1. - .0576 / (m - .52); c = mix(c * n / m, vec3(n), .12 * smoothstep(.76, 3., m)); }\n' +
    '  float a = clamp(t.a, 0., 1.); o = vec4(srgb(clamp(c, 0., 1.)) * a, a); }';

  function inflate(b64) {
    var s = atob(b64), u = new Uint8Array(s.length);
    for (var i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
    return new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer();
  }

  // ───────── 查看器 ─────────
  function viewer(el, head, buf, opt) {
    var h = LAB.h, H = opt.height, cv = h('canvas', { tabindex: 0, role: 'img', 'aria-label': '可以转动的模型。方向键转动，加减号缩放，0 复位', style: 'display:block;width:100%;height:' + H + 'px;cursor:grab;touch-action:none;outline-offset:-2px' });
    var gl = cv.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false, preserveDrawingBuffer: !!opt.keep });
    if (!gl || !gl.getExtension('EXT_color_buffer_float')) { el.appendChild(h('p', { class: 'hint', text: '这个浏览器不支持 WebGL2，只能看图片。' })); return null; }
    var tag = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    tag.setAttribute('class', 's3-tags');
    el.appendChild(h('div', { class: 's3-stage' }, [cv])); el.lastChild.appendChild(tag);

    function prog(v, f) {
      var p = gl.createProgram();
      [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]].forEach(function (x) {
        var s = gl.createShader(x[0]); gl.shaderSource(s, x[1]); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
        gl.attachShader(p, s);
      });
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
      var u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
      for (var i = 0; i < n; i++) { var a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); }
      return { p: p, u: u };
    }
    var P = { main: prog(VS, FS), floor: prog(VS, FLOOR), depth: prog(VS, DEPTH), mix: prog(QUAD, MIX), show: prog(QUAD, SHOW) };

    // 单位立方体，给长方体用
    var cube = [];
    [[0, 1, 2], [1, 2, 0], [2, 0, 1]].forEach(function (ax) {
      [0, 1].forEach(function (s) {
        var c = [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]];
        if (!s) c.reverse();
        c.forEach(function (q) { var v = [0, 0, 0], n = [0, 0, 0]; v[ax[2]] = s; v[ax[0]] = q[0]; v[ax[1]] = q[1]; n[ax[2]] = s ? 1 : -1; cube.push(v[0], v[1], v[2], n[0], n[1], n[2]); });
      });
    });
    function buffer(target, data) { var b = gl.createBuffer(); gl.bindBuffer(target, b); gl.bufferData(target, data, gl.STATIC_DRAW); return b; }
    var parts = head.parts.map(function (r) {
      var v = gl.createVertexArray(), q = { vao: v, g: r.g, m: r.m, s: r.s, box: r.k === 'box' };
      gl.bindVertexArray(v);
      if (q.box) {
        buffer(gl.ARRAY_BUFFER, new Float32Array(cube));
        gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12);
        buffer(gl.ARRAY_BUFFER, new Uint8Array(buf, r.at, r.n * 12));
        [2, 3].forEach(function (k) { gl.enableVertexAttribArray(k); gl.vertexAttribPointer(k, 3, gl.UNSIGNED_SHORT, true, 12, (k - 2) * 6); gl.vertexAttribDivisor(k, 1); });
        q.n = r.n;
      } else {
        buffer(gl.ARRAY_BUFFER, new Uint8Array(buf, r.at, r.nv * 9));
        gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.UNSIGNED_SHORT, true, 6, 0); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.BYTE, true, 3, r.nv * 6);
        buffer(gl.ELEMENT_ARRAY_BUFFER, new Uint8Array(buf, r.idx, r.ni * r.w));
        q.n = r.ni; q.type = r.w === 2 ? gl.UNSIGNED_SHORT : gl.UNSIGNED_INT;
      }
      return q;
    });
    var plane = gl.createVertexArray();
    gl.bindVertexArray(plane);
    buffer(gl.ARRAY_BUFFER, new Float32Array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 1, 0]));
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    gl.bindVertexArray(null);

    // 范围：归一化以后最长的一边是 1
    var top = [0, 0, 0];
    head.parts.forEach(function (r, k) {
      var u = new Uint16Array(buf.slice(r.at, r.at + (r.k === 'box' ? r.n * 12 : r.nv * 6))), a = [1e9, 1e9, 1e9], b = [0, 0, 0];
      for (var i = 0; i < u.length; i++) { if (u[i] > b[i % 3]) b[i % 3] = u[i]; if (u[i] < a[i % 3]) a[i % 3] = u[i]; }
      for (i = 0; i < 3; i++) top[i] = Math.max(top[i], b[i]);
      parts[k].c = [0, 1, 2].map(function (j) { return (a[j] + b[j]) / 2 / 65535; });
    });
    top = top.map(function (v) { return v / 65535; });
    var mid = [top[0] / 2, top[1] / 2, top[2] / 2], rad = Math.sqrt(dot(mid, mid));
    parts.forEach(function (p) { p.c = sub(p.c, mid); });

    var SM = 1536, shadow = gl.createTexture(), sfb = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, shadow);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, SM, SM, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
    [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
      [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]].forEach(function (x) { gl.texParameteri(gl.TEXTURE_2D, x[0], x[1]); });
    gl.bindFramebuffer(gl.FRAMEBUFFER, sfb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadow, 0);

    var W = 0, dpr = 1, T = null;
    function target(w, hh, depth) {
      var t = gl.createTexture(), f = gl.createFramebuffer();
      gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, hh, 0, gl.RGBA, gl.HALF_FLOAT, null);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
      if (depth) { var r = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, r); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, hh); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, r); }
      return { t: t, f: f };
    }
    function size() {
      var w = Math.max(200, Math.round(cv.clientWidth || 800)), d = Math.min(2, window.devicePixelRatio || 1);
      if (w === W && d === dpr && T) return;
      W = w; dpr = d; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
      if (T) [T.now, T.a, T.b].forEach(function (x) { gl.deleteTexture(x.t); gl.deleteFramebuffer(x.f); });
      T = { now: target(cv.width, cv.height, true), a: target(cv.width, cv.height), b: target(cv.width, cv.height) };
    }

    // ── 状态 ──
    var st = { az: head.azim, el: head.elev, zoom: 1, px: 0, py: 0, boom: 0, step: opt.step || 1, off: {}, tags: true }, N = 0, queued = false, dead = false, moving = false, TOTAL = 96;
    var F = 2 * head.lens / 36, view = null;
    function vis(p) { return !st.off[p.g] && p.s[0] <= st.step && (!p.s[1] || st.step <= p.s[1]); }
    var lift = {}; head.groups.forEach(function (g) { lift[g.id] = g.lift.map(function (v) { return v / head.span; }); });
    function shift(g) { var l = lift[g] || [0, 0, 0]; return [l[0] * st.boom, l[1] * st.boom, l[2] * st.boom]; }

    function camera() {                                        // 距离：让外框的八个角正好装得下（和 Blender 里的算法一样，再乘上缩放）
      var a = st.az * Math.PI / 180, e = st.el * Math.PI / 180, back = [Math.sin(a) * Math.cos(e), -Math.cos(a) * Math.cos(e), Math.sin(e)];
      var up = Math.abs(st.el) > 89 ? [-Math.sin(a), Math.cos(a), 0] : [0, 0, 1], x = norm(cross(up, back)), y = cross(back, x), asp = W / H, fx = F / (asp >= 1 ? 1 : asp), fy = fx * asp;
      var nr = head.steps[st.step - 1] && head.steps[st.step - 1].near, key = W + '/' + st.boom.toFixed(2) + '/' + (nr ? st.step : 0);
      if (camera.key !== key) {                                // 拆开以后东西变高了，要退远一点
        var d = 4, ox = 0, oy = 0, A = head.azim * Math.PI / 180, E = head.elev * Math.PI / 180, B = [Math.sin(A) * Math.cos(E), -Math.cos(A) * Math.cos(E), Math.sin(E)], X = norm(cross([0, 0, 1], B)), Y = cross(B, X);
        for (var it = 0; it < 30; it++) {
          var m = [1e9, -1e9, 1e9, -1e9], k;
          for (k = 0; k < 8; k++) {
            var c = [(k & 1 ? 1 : -1) * (mid[0] + st.boom * side), (k & 2 ? 1 : -1) * (mid[1] + st.boom * side), (k & 4 ? 1 : -1) * (mid[2] + st.boom * boomMid)], z = d - dot(c, B), u = (dot(c, X) - ox) / z, v = (dot(c, Y) - oy) / z;
            m = [Math.min(m[0], u), Math.max(m[1], u), Math.min(m[2], v), Math.max(m[3], v)];
          }
          ox += (m[0] + m[1]) / 2 * d; oy += (m[2] + m[3]) / 2 * d; d *= Math.max((m[1] - m[0]) / 2 * fx, (m[3] - m[2]) / 2 * fy) / 0.90;
        }
        camera.base = d; camera.key = key; camera.k = 1; camera.c = [0, 0, 0]; camera.r = 0;
        if (nr) {                                                // 凑近看的步骤：站在原地，换一支更长的镜头
          var hf = [0, 1, 2].map(function (i) { return (nr[1][i] - nr[0][i]) / 2 / head.span; }), mu = 1e-6;
          for (k = 0; k < 8; k++) { c = [(k & 1 ? 1 : -1) * hf[0], (k & 2 ? 1 : -1) * hf[1], (k & 4 ? 1 : -1) * hf[2]]; z = d - dot(c, B); mu = Math.max(mu, Math.abs(dot(c, X)) / z * fx, Math.abs(dot(c, Y)) / z * fy); }
          camera.k = Math.max(1, 0.9 / mu); camera.r = Math.sqrt(dot(hf, hf)); camera.c = [0, 1, 2].map(function (i) { return ((nr[0][i] + nr[1][i]) / 2 - head.lo[i]) / head.span - mid[i]; });
        }
      }
      fx *= camera.k; fy *= camera.k;
      var dist = camera.base / st.zoom, o = camera.c, at = [o[0] + x[0] * st.px + y[0] * st.py, o[1] + x[1] * st.px + y[1] * st.py, o[2] + x[2] * st.px + y[2] * st.py + st.boom * boomMid], eye = [at[0] + back[0] * dist, at[1] + back[1] * dist, at[2] + back[2] * dist];
      view = { eye: eye, x: x, y: y, dist: dist, vp: mul(persp(fy, asp, Math.max(0.01, dist - 3), dist + 6), look(eye, at, up)), px: fy };
      return view;
    }
    var side = Math.max.apply(null, head.groups.map(function (g) { return Math.max(Math.abs(g.lift[0]), Math.abs(g.lift[1])) / head.span; }).concat([0]));
    var boomMid = Math.max.apply(null, head.groups.map(function (g) { return g.lift[2] / head.span; }).concat([0])) / 2;

    function draw(p, prg) {
      gl.uniform3fv(prg.u.off, shift(p.g)); gl.uniform1f(prg.u.isbox, p.box ? 1 : 0); gl.bindVertexArray(p.vao);
      if (p.box) gl.drawArraysInstanced(gl.TRIANGLES, 0, 36, p.n); else gl.drawElements(gl.TRIANGLES, p.n, p.type, 0);
    }
    function pass(i, fast) {                                   // 第 i 遍：选一个光的方向，先画阴影贴图，再画画面
      var u1 = (0.5 + i * 0.7548776662) % 1, u2 = (0.5 + i * 0.5698402910) % 1, key = fast || i % 2 === 0, d, lp;
      var K = norm([view.x[0] * -0.75 + view.y[0] * 0.2, view.x[1] * -0.75 + view.y[1] * 0.2, 1.05]);
      if (key) {
        var r = fast ? 0 : 0.30 * Math.sqrt(u1), t = 6.2832 * u2, a = norm(cross(K, [0.3, 0.9, 0.1])), b = cross(K, a);
        d = norm([K[0] + r * (Math.cos(t) * a[0] + Math.sin(t) * b[0]), K[1] + r * (Math.cos(t) * a[1] + Math.sin(t) * b[1]), K[2] + r * (Math.cos(t) * a[2] + Math.sin(t) * b[2])]);
        lp = fast ? 2.1 : 4.2;
      } else { var z = 0.06 + 0.94 * u1, s = Math.sqrt(1 - z * z); d = [s * Math.cos(6.2832 * u2), s * Math.sin(6.2832 * u2), z]; lp = 6.2832 * 2 * (0.34 + 0.34 * z); }
      var R = rad * (1 + 1.2 * st.boom * boomMid / rad) + 0.02, c = [camera.c[0], camera.c[1], camera.c[2] + st.boom * boomMid], wide = camera.r ? Math.min(R, 2.6 * camera.r * Math.max(1, 1 / st.zoom)) : R;      // 凑近看时阴影贴图也只管这一小块，才够细
      if (camera.r) R *= 2;
      var lv = mul(ortho(wide, 0.01, 4 * R), look([c[0] + d[0] * 2 * R, c[1] + d[1] * 2 * R, c[2] + d[2] * 2 * R], c, Math.abs(d[2]) > 0.98 ? [0, 1, 0] : [0, 0, 1]));
      gl.bindFramebuffer(gl.FRAMEBUFFER, sfb); gl.viewport(0, 0, SM, SM); gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND);
      gl.useProgram(P.depth.p); gl.uniformMatrix4fv(P.depth.u.vp, false, lv); gl.uniform3fv(P.depth.u.mid, mid);
      parts.forEach(function (p) { if (vis(p) && p.m[5] > 0.5) draw(p, P.depth); });

      var j = fast ? [0, 0] : [((i * 0.7548776662) % 1 - 0.5) * 2 / cv.width, ((i * 0.5698402910) % 1 - 0.5) * 2 / cv.height], vp = new Float32Array(view.vp);
      for (var k = 0; k < 4; k++) { vp[k * 4] += j[0] * vp[k * 4 + 3]; vp[k * 4 + 1] += j[1] * vp[k * 4 + 3]; }
      gl.bindFramebuffer(gl.FRAMEBUFFER, T.now.f); gl.viewport(0, 0, cv.width, cv.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, shadow);
      if (st.el > 0) {                                         // 地面只画影子
        var g = P.floor, reach = 1.5 * rad; gl.useProgram(g.p); gl.uniformMatrix4fv(g.u.vp, false, vp); gl.uniform3fv(g.u.mid, [0, 0, 0]);
        gl.uniform3fv(g.u.off, [-reach, -reach, -mid[2] - 0.002]); gl.uniform1f(g.u.isbox, 1); gl.uniform1i(g.u.sm, 0); gl.uniformMatrix4fv(g.u.lvp, false, lv); gl.uniform1f(g.u.reach, reach);
        gl.uniform1f(g.u.share, fast ? 0.30 : key ? 0.5 : 0.62 * d[2] * 2);
        gl.bindVertexArray(plane); gl.vertexAttrib3f(2, 0, 0, 0); gl.vertexAttrib3f(3, 2 * reach, 2 * reach, 0); gl.depthMask(false); gl.drawArrays(gl.TRIANGLES, 0, 6); gl.depthMask(true);
      }
      var m = P.main; gl.useProgram(m.p); gl.uniformMatrix4fv(m.u.vp, false, vp); gl.uniform3fv(m.u.mid, mid); gl.uniform3fv(m.u.eye, view.eye); gl.uniform3fv(m.u.ld, d); gl.uniform1f(m.u.lp, lp);
      gl.uniform1i(m.u.sm, 0); gl.uniformMatrix4fv(m.u.lvp, false, lv); gl.uniform1f(m.u.sky, 0.62); gl.uniform1f(m.u.fast, fast ? 1 : 0); gl.uniform1f(m.u.gap, wide / R);
      function paint(p) { gl.uniform3f(m.u.color, p.m[0], p.m[1], p.m[2]); gl.uniform1f(m.u.metal, p.m[3]); gl.uniform1f(m.u.rough, p.m[4]); gl.uniform1f(m.u.alpha, p.m[5]); draw(p, m); }
      parts.forEach(function (p) { if (vis(p) && p.m[5] >= 1) paint(p); });
      var soft = parts.filter(function (p) { return vis(p) && p.m[5] < 1; });      // 半透明的后画：远的先画；每一件先画背面再画正面，才不会里外颠倒
      soft.forEach(function (p) { var o = shift(p.g), q = [p.c[0] + o[0] - view.eye[0], p.c[1] + o[1] - view.eye[1], p.c[2] + o[2] - view.eye[2]]; p.far = dot(q, q); });
      soft.sort(function (a, b) { return b.far - a.far; });
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.enable(gl.CULL_FACE);
      soft.forEach(function (p) { gl.depthMask(false); gl.cullFace(gl.FRONT); paint(p); gl.depthMask(p.m[5] > 0.8); gl.cullFace(gl.BACK); paint(p); });
      gl.disable(gl.CULL_FACE); gl.depthMask(true); gl.disable(gl.BLEND);
    }
    function full(prg, tex, out) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, out); gl.viewport(0, 0, cv.width, cv.height); gl.disable(gl.DEPTH_TEST); gl.useProgram(prg.p);
      tex.forEach(function (t, k) { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D, t[1]); gl.uniform1i(prg.u[t[0]], k); });
    }
    function frame() {
      queued = false;
      if (dead || !cv.isConnected) return;
      size();
      if (N === 0) { camera(); tags(); }
      if (moving) { pass(0, true); full(P.show, [['now', T.now.t]], null); gl.bindVertexArray(plane); gl.drawArrays(gl.TRIANGLES, 0, 6); return; }
      for (var n = N === 0 ? 10 : 3; n > 0 && N < TOTAL; n--) {
        pass(N, false);
        full(P.mix, [['old', T.a.t], ['now', T.now.t]], T.b.f); gl.uniform1f(P.mix.u.k, 1 / (N + 1)); gl.bindVertexArray(plane); gl.drawArrays(gl.TRIANGLES, 0, 6);
        var t = T.a; T.a = T.b; T.b = t; N++;
      }
      full(P.show, [['now', T.a.t]], null); gl.bindVertexArray(plane); gl.drawArrays(gl.TRIANGLES, 0, 6);
      if (N < TOTAL) ask();
    }
    function finish() { N = 0; moving = false; size(); while (N < TOTAL) { queued = true; frame(); } }        // 一次算完，给截图和测试用
    function ask() { if (!queued) { queued = true; requestAnimationFrame(frame); } }
    function change() { N = 0; ask(); }

    // ── 文字：左右各一列，和图片上的排法一样 ──
    var pen = document.createElement('canvas').getContext('2d'); pen.font = '640 13px ' + (getComputedStyle(el).fontFamily || 'sans-serif');
    function tags() {
      tag.setAttribute('viewBox', '0 0 ' + W + ' ' + H); tag.innerHTML = '';
      if (!st.tags) return;
      var side = { L: [], R: [] }, svg = '';
      head.labels.forEach(function (q) {
        if (q.steps[0] > st.step || st.step > q.steps[1] || st.off[q.g]) return;
        var o = shift(q.g), p = [0, 1, 2].map(function (i) { return (q.at[i] - head.lo[i]) / head.span - mid[i] + o[i]; }), v = view.vp;
        var w = v[3] * p[0] + v[7] * p[1] + v[11] * p[2] + v[15], x = ((v[0] * p[0] + v[4] * p[1] + v[8] * p[2] + v[12]) / w * 0.5 + 0.5) * W, y = (0.5 - (v[1] * p[0] + v[5] * p[1] + v[9] * p[2] + v[13]) / w * 0.5) * H;
        if (w > 0 && x > 0 && x < W && y > 0 && y < H) side[x < W / 2 ? 'L' : 'R'].push([x, y, q.t]);
      });
      ['L', 'R'].forEach(function (s) {
        var a = side[s].sort(function (p, q) { return p[1] - q[1]; }), last = -20;
        a.forEach(function (q) { q[3] = Math.max(q[1], last + 22, 14); last = q[3]; });
        for (var i = a.length - 1, lim = H - 12; i >= 0; i--) { a[i][3] = Math.min(a[i][3], lim); lim = a[i][3] - 22; }
        a.forEach(function (q) {
          var x0 = s === 'L' ? 12 : W - 12, tw = pen.measureText(q[2]).width;
          var x1 = s === 'L' ? x0 + tw + 6 : x0 - tw - 6, d = 'M' + x1 + ',' + q[3] + ' L' + (x1 + (s === 'L' ? 10 : -10)) + ',' + q[3] + ' L' + q[0].toFixed(1) + ',' + q[1].toFixed(1);
          svg += '<path class="s3-halo" d="' + d + '"/><path class="s3-lead" d="' + d + '"/><circle class="s3-dot" r="3.2" cx="' + q[0].toFixed(1) + '" cy="' + q[1].toFixed(1) + '"/><text class="s3-text" x="' + x0 + '" y="' + q[3] + '" dy=".35em" text-anchor="' + (s === 'L' ? 'start' : 'end') + '">' +
            q[2].replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</text>';
        });
      });
      tag.innerHTML = svg;
    }

    // ── 手势 ──
    var ptr = {}, n0 = 0, pinch = 0, timer = 0;
    function move() { moving = true; clearTimeout(timer); timer = setTimeout(function () { moving = false; change(); }, 90); change(); }
    function turn(dx, dy) { st.az -= dx; st.el = Math.max(-20, Math.min(90, st.el + dy)); move(); }
    function zoom(k) { st.zoom = Math.max(0.5, Math.min(24, st.zoom * k)); move(); }
    function pan(dx, dy) { var s = view ? view.dist * 2 / (view.px * H) : 0.002; st.px -= dx * s; st.py += dy * s; move(); }
    cv.addEventListener('pointerdown', function (e) { cv.setPointerCapture(e.pointerId); ptr[e.pointerId] = [e.clientX, e.clientY, e.button === 2 || e.shiftKey]; n0 = Object.keys(ptr).length; pinch = 0; cv.style.cursor = 'grabbing'; cv.focus({ preventScroll: true }); });
    cv.addEventListener('pointermove', function (e) {
      var p = ptr[e.pointerId]; if (!p) return;
      var dx = e.clientX - p[0], dy = e.clientY - p[1]; p[0] = e.clientX; p[1] = e.clientY;
      if (n0 === 1) { if (p[2]) pan(dx, dy); else turn(dx * 0.4, dy * 0.4); }
      else { var k = Object.keys(ptr), a = ptr[k[0]], b = ptr[k[1]], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(d / pinch); pinch = d; pan(dx / 2, dy / 2); }
    });
    ['pointerup', 'pointercancel'].forEach(function (t) { cv.addEventListener(t, function (e) { delete ptr[e.pointerId]; n0 = Object.keys(ptr).length; pinch = 0; cv.style.cursor = 'grab'; }); });
    cv.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    cv.addEventListener('wheel', function (e) { if (document.activeElement !== cv && !e.ctrlKey) return; e.preventDefault(); zoom(Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015))); }, { passive: false });
    cv.addEventListener('dblclick', reset);
    cv.addEventListener('keydown', function (e) {
      var k = { ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, 6], ArrowDown: [0, -6] }[e.key];
      if (k) turn(-k[0], k[1]); else if (e.key === '+' || e.key === '=') zoom(1.2); else if (e.key === '-') zoom(1 / 1.2); else if (e.key === '0') reset(); else return;
      e.preventDefault(); e.stopPropagation();
    });
    function reset() { st.az = head.azim; st.el = head.elev; st.zoom = 1; st.px = st.py = 0; change(); }
    addEventListener('resize', function () { if (!dead && cv.isConnected && Math.max(200, Math.round(cv.clientWidth || 800)) !== W) change(); });
    ask();
    return { st: st, finish: finish, change: change, reset: reset, zoom: zoom, turn: turn, done: function () { dead = true; var x = gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); }, passes: function () { return N; } };
  }

  // ───────── 图片、步骤、按钮 ─────────
  window.LAB_WIDGETS = window.LAB_WIDGETS || {};
  window.LAB_WIDGETS.scene3d = function (el, args) {
    var h = LAB.h, still = el.querySelector('.s3-still'), pics = [].slice.call(still.querySelectorAll('.s3-pic')), many = args.steps && args.steps.length > 1, step = 1, V = null, box = null;
    var bar = h('div', { class: 's3-bar' }), say = h('div', { class: 's3-say', 'aria-live': 'polite' }), chips = [];
    function go(k) {
      step = Math.max(1, Math.min(pics.length, k));
      pics.forEach(function (p, i) { p.hidden = i !== step - 1; });
      chips.forEach(function (c, i) { c.classList.toggle('on', i === step - 1); c.setAttribute('aria-pressed', i === step - 1 ? 'true' : 'false'); });
      if (many) { say.innerHTML = ''; say.appendChild(h('b', { text: step + '. ' + args.steps[step - 1][0] })); if (args.steps[step - 1][1]) say.appendChild(h('span', { text: args.steps[step - 1][1] })); }
      if (V) { V.st.step = step; V.change(); }
    }
    if (many) {
      var seg = h('div', { class: 'seg' }, args.steps.map(function (s, i) { var b = h('button', { type: 'button', title: s[0], text: String(i + 1), onclick: function () { go(i + 1); } }); chips.push(b); return b; }));
      bar.appendChild(h('button', { type: 'button', class: 'b', 'aria-label': '上一步', text: '‹', onclick: function () { go(step - 1); } }));
      bar.appendChild(seg);
      bar.appendChild(h('button', { type: 'button', class: 'b', 'aria-label': '下一步', text: '›', onclick: function () { go(step + 1); } }));
      el.appendChild(say);
    }
    var can = args.model && typeof DecompressionStream === 'function' && !!window.WebGL2RenderingContext, tools = h('div', { class: 's3-tools', hidden: 'hidden' });
    var btn = h('button', { type: 'button', class: 'b s3-spin', text: '转动模型', onclick: function () { if (V) close(); else open(); } });
    if (can) bar.appendChild(btn);
    if (can || many) el.appendChild(bar);
    el.appendChild(tools);
    function close() { V.done(); V = null; box.remove(); tools.innerHTML = ''; tools.hidden = true; still.hidden = false; btn.textContent = '转动模型'; }
    function open() {
      btn.disabled = true; btn.textContent = '载入中…';
      function fail(e) { btn.disabled = false; btn.textContent = '转动模型'; tools.hidden = false; tools.textContent = '模型载入失败' + (e && e.message ? '：' + e.message : ''); }
      function ready() {
        var m = (window.MODEL3D || {})[args.name]; if (!m) return fail();
        inflate(m.data).then(function (buf) {
          box = h('div', { class: 's3-live' }); still.hidden = true; el.insertBefore(box, still);
          V = viewer(box, m.head, buf, { height: args.h, step: step }); btn.disabled = false; btn.textContent = V ? '回到图片' : '转动模型';
          if (V) controls(m.head); else still.hidden = false;
        }).catch(fail);
      }
      if ((window.MODEL3D || {})[args.name]) return ready();
      var s = document.createElement('script'); s.src = args.base + '3d/' + args.name + '.m3d.js'; s.onload = ready; s.onerror = function () { fail(); }; document.head.appendChild(s);
    }
    function controls(head) {
      tools.innerHTML = ''; tools.hidden = false;
      var gs = head.groups.filter(function (g) { return head.parts.some(function (p) { return p.g === g.id; }); });
      if (gs.length > 1) tools.appendChild(h('div', { class: 's3-layers' }, gs.map(function (g) {
        var b = h('button', { type: 'button', class: 'b on', 'aria-pressed': 'true', text: g.title, onclick: function () { var off = V.st.off[g.id] = !V.st.off[g.id]; b.classList.toggle('on', !off); b.setAttribute('aria-pressed', off ? 'false' : 'true'); V.change(); } });
        return b;
      })));
      var row = h('div', { class: 'wrow' });
      if (gs.some(function (g) { return g.lift.some(function (v) { return v; }); })) {
        var r = h('input', { type: 'range', min: 0, max: 100, value: 0, 'aria-label': '拆开', oninput: function () { V.st.boom = r.value / 100; V.change(); } });
        row.appendChild(h('label', {}, ['拆开', r]));
      }
      row.appendChild(h('button', { type: 'button', class: 'b', text: '隐藏文字', onclick: function () { V.st.tags = !V.st.tags; this.textContent = V.st.tags ? '隐藏文字' : '显示文字'; V.change(); } }));
      row.appendChild(h('button', { type: 'button', class: 'b', text: '放大', onclick: function () { V.zoom(1.25); } }));
      row.appendChild(h('button', { type: 'button', class: 'b', text: '缩小', onclick: function () { V.zoom(0.8); } }));
      row.appendChild(h('button', { type: 'button', class: 'b', text: '复位', onclick: function () { V.reset(); } }));
      row.appendChild(h('span', { class: 'hint', text: '拖动旋转；按住 Shift 拖动平移；点一下画面以后滚轮缩放' }));
      tools.appendChild(row);
    }
    el.s3 = { open: open, viewer: function () { return V; } };
    go(1);
  };
})();
