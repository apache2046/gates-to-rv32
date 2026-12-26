"""画三维图的积木，在 Blender 里运行（由 tools/blend/render.py 启动，不要直接用 python3 运行）。

一个场景是 src/scenes/<名字>.py，长这样：

    from kit import Scene
    s = Scene(azim=-35, elev=28)                          相机绕着东西转多少度、抬多高；距离自动算，东西总是刚好装满画面
    with s.group("sub", "硅衬底"):                          一组东西：查看器里可以单独开关，爆炸图里一起挪动
        s.box("psub", (0, 0, -1), (4, 2, 0))              材料、一个角、对角。单位随你（µm、mm 都行），全场景一致就好
    with s.group("gate", "栅极", lift=(0, 0, 1.5)):        lift：爆炸图拉到头时挪多远
        s.box("poly", (1.8, 0, .02), (2.2, 2, .4))
    s.label("栅极", (2, 0, .4), sub="多晶硅", side="L")     网页上叠加的文字：指着哪一点，放在左边还是右边
    s.done()

分步骤的场景：k = s.step("长一层氧化物", "一句说明") 之后造出来的东西从这一步开始出现；造的时候写 until=k 表示到第 k 步（含）为止。每一步一张图，相机不动。
文字也一样：写在哪一步之后就从哪一步开始显示，steps=(a, b) 限定从第几步到第几步。
凑近看：s.step("焊球", "……", near=((x,y,z),(x,y,z)))，这一步只看这个范围，放大到满幅；前一步的图上会用虚线框出它在哪里。
材料的名字见 MATERIALS。颜色和书里二维图的含义一致：N 型源漏青色，P 型橙色，多晶硅红色，各层金属和版图里同色。
"""
from __future__ import annotations

import json
import math
import sys
from contextlib import contextmanager

import bmesh
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

# 名字: (颜色, 金属度, 粗糙度, 不透明度)
MATERIALS = {
    # 硅片里
    "silicon": ("#8593a8", 0.0, 0.42, 1), "psub": ("#93a1b5", 0.0, 0.5, 1), "pwell": ("#a9c4a4", 0.0, 0.5, 1), "nwell": ("#7f9fd6", 0.0, 0.5, 1),
    "ndiff": ("#1fa79b", 0.0, 0.45, 1), "pdiff": ("#e39223", 0.0, 0.45, 1), "ldd_n": ("#7accc4", 0.0, 0.45, 1), "ldd_p": ("#efc27c", 0.0, 0.45, 1),
    "channel": ("#ffd83d", 0.0, 0.35, 1), "depletion": ("#dfe7f2", 0.0, 0.5, 0.55),
    # 绝缘
    "oxide": ("#cfe0ee", 0.0, 0.12, 0.30), "sti": ("#e4ebf2", 0.0, 0.45, 1), "gateox": ("#f4f7fb", 0.0, 0.3, 1), "nitride": ("#8fb8a8", 0.0, 0.4, 1), "spacer": ("#c9d6b8", 0.0, 0.45, 1),
    "highk": ("#b48ae0", 0.0, 0.35, 1), "lowk": ("#d9d2ee", 0.0, 0.2, 0.25), "resist": ("#d98b4a", 0.0, 0.3, 0.92), "polyimide": ("#c98a2b", 0.0, 0.35, 0.85),
    # 导体，按版图里的颜色
    "poly": ("#d8413c", 0.0, 0.42, 1), "licon": ("#c9d0da", 1.0, 0.32, 1), "li1": ("#8f7cf0", 0.55, 0.35, 1), "mcon": ("#c9d0da", 1.0, 0.32, 1), "via": ("#c9d0da", 1.0, 0.32, 1),
    "met1": ("#2f86ea", 0.55, 0.32, 1), "met2": ("#ea6420", 0.55, 0.32, 1), "met3": ("#00a888", 0.55, 0.32, 1), "met4": ("#d99a10", 0.55, 0.32, 1), "met5": ("#e0488a", 0.55, 0.32, 1),
    # 导体，按真实的样子
    "copper": ("#c9713f", 1.0, 0.28, 1), "aluminium": ("#d3d7dc", 1.0, 0.3, 1), "tungsten": ("#8d939c", 1.0, 0.35, 1), "gold": ("#e8b23a", 1.0, 0.22, 1), "silver": ("#e3e6ea", 1.0, 0.2, 1),
    "tin": ("#c6cad0", 1.0, 0.33, 1), "solder": ("#b9bec6", 1.0, 0.24, 1), "silicide": ("#9aa7bd", 0.8, 0.35, 1), "tin_nitride": ("#b99243", 0.9, 0.4, 1), "steel": ("#a9afb8", 1.0, 0.36, 1),
    # 封装和电路板
    "mold": ("#23262b", 0.0, 0.62, 1), "mold_clear": ("#4a525e", 0.0, 0.3, 0.22), "epoxy": ("#5d6673", 0.0, 0.5, 1), "underfill": ("#7a8797", 0.0, 0.35, 0.55), "die": ("#4d5a6d", 0.25, 0.22, 1),
    "laminate": ("#c8b27a", 0.0, 0.55, 1), "prepreg": ("#d8c794", 0.0, 0.55, 1), "fr4": ("#bfa86a", 0.0, 0.6, 1), "mask": ("#0e6b45", 0.0, 0.32, 1), "mask_clear": ("#128a59", 0.0, 0.25, 0.45),
    "silk": ("#f2f4f6", 0.0, 0.55, 1), "enig": ("#e6bd57", 1.0, 0.26, 1), "ceramic": ("#e9e3d6", 0.0, 0.55, 1), "blackplastic": ("#1d1f23", 0.0, 0.5, 1), "whiteplastic": ("#e8eaed", 0.0, 0.45, 1),
    # 别的
    "glass": ("#cfe6f5", 0.0, 0.03, 0.20), "quartz": ("#dbeaf3", 0.0, 0.04, 0.28), "chrome": ("#5d636c", 1.0, 0.18, 1), "water": ("#6fb4e8", 0.0, 0.05, 0.35), "uv": ("#9a5cf0", 0.0, 0.5, 0.35),
    "light": ("#ffe48a", 0.0, 0.5, 0.45), "heat": ("#ff7a45", 0.0, 0.5, 0.6), "white": ("#f1f3f6", 0.0, 0.5, 1), "grey": ("#9aa3af", 0.0, 0.5, 1), "dark": ("#3b434e", 0.0, 0.5, 1), "red": ("#d8413c", 0.0, 0.4, 1),
    "blue": ("#2f6fe0", 0.0, 0.4, 1), "green": ("#23995a", 0.0, 0.4, 1), "yellow": ("#f0c02c", 0.0, 0.4, 1), "phos": ("#1fa79b", 0.0, 0.3, 1), "boron": ("#e39223", 0.0, 0.3, 1), "electron": ("#2f7bff", 0.0, 0.25, 1),
    "hole": ("#ff8a3c", 0.0, 0.25, 1),
}


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(hexa: str) -> tuple[float, float, float]:
    return tuple(_lin(int(hexa[i:i + 2], 16) / 255) for i in (1, 3, 5))


class Scene:
    def __init__(self, azim: float = -35, elev: float = 28, lens: float = 85, size: tuple[int, int] = (1500, 1000), margin: float = 0.085, ortho: bool = False,
                 zscale: float = 1.0, shadow: bool = True, exposure: float = 0.0, fit=None):
        """azim：0 是从正前方（-y）看，往右转为正。fit：只让这个范围 ((x,y,z),(x,y,z)) 装满画面，别的可以出画。"""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.sc = bpy.context.scene
        self.opt = json.loads(sys.argv[sys.argv.index("--") + 3]) if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 3 else {}
        self.azim, self.elev, self.lens, self.size, self.margin, self.ortho = azim, elev, lens, size, margin, ortho
        self.zscale, self.shadow, self.exposure, self.fit = zscale, shadow, exposure, fit
        self.root = bpy.data.objects.new("root", None)
        self.sc.collection.objects.link(self.root)
        self.objs: list[dict] = []                   # {ob, group, mat, born, dies, boxes}
        self.groups: list[dict] = []
        self.labels: list[dict] = []
        self.dims: list[dict] = []
        self.steps: list[dict] = []
        self._group = None
        self._cut: list = []
        self._mats: dict = {}

    # ───────── 分组、步骤 ─────────
    @contextmanager
    def group(self, gid: str, title: str = "", lift=(0, 0, 0)):
        g = next((g for g in self.groups if g["id"] == gid), None)
        if g is None:
            g = {"id": gid, "title": title or gid, "lift": [float(v) for v in ((0, 0, lift) if isinstance(lift, (int, float)) else lift)]}
            self.groups.append(g)
        old, self._group = self._group, g
        yield g
        self._group = old

    def step(self, title: str, note: str = "", near=None) -> int:
        """开始新的一步。near：((x,y,z),(x,y,z))，这一步只看这个范围；相机站的地方不变，别的步骤不受影响。"""
        rec = {"title": title, "note": note}
        if near:
            a, b = ((*p[:2], p[2] * self.zscale) for p in near)
            rec["near"] = [[float(min(u, v)) for u, v in zip(a, b)], [float(max(u, v)) for u, v in zip(a, b)]]
        self.steps.append(rec)
        return len(self.steps)

    @contextmanager
    def cutaway(self, a, b):
        """里面造出来的东西，都被 a 到 b 这个长方体挖掉一块（剖开看里面）。可以嵌套。"""
        self._cut.append((a, b))
        yield
        self._cut.pop()

    # ───────── 材料 ─────────
    def material(self, name: str, tint: str | None = None, alpha: float | None = None):
        key = (name, tint, alpha)
        if key in self._mats:
            return self._mats[key]
        if name not in MATERIALS:
            raise SystemExit(f"没有这种材料：{name}。有的是：{' '.join(MATERIALS)}")
        color, metal, rough, op = MATERIALS[name]
        color, op = tint or color, op if alpha is None else alpha
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (*rgb(color), 1)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rough
        b.inputs["Specular IOR Level"].default_value = 0.4
        if op < 1:                                    # 半透明：正面看过去淡，斜着看浓一点，像玻璃的边
            b.inputs["Alpha"].default_value = op
            fres = nt.nodes.new("ShaderNodeLayerWeight")
            fres.inputs[0].default_value = 0.35
            mul = nt.nodes.new("ShaderNodeMapRange")
            mul.inputs[3].default_value, mul.inputs[4].default_value = op, min(1.0, op * 1.9 + 0.12)
            nt.links.new(fres.outputs["Facing"], mul.inputs[0])
            nt.links.new(mul.outputs[0], b.inputs["Alpha"])
        m["kit"] = [*rgb(color), metal, rough, op]
        self._mats[key] = m
        return m

    # ───────── 几何 ─────────
    def _add(self, me, mat: str, name: str, until: int | None, bevel: float, tint, alpha, smooth: bool, boxes=None, segments: int = 2):
        ob = bpy.data.objects.new(name or mat, me)
        self.sc.collection.objects.link(ob)
        ob.parent = self.root
        me.materials.append(self.material(mat, tint, alpha))
        for k, (a, b) in enumerate(self._cut):
            cutter = bpy.data.objects.new("cutter", self._box_mesh([(*a, *b)]))
            self.sc.collection.objects.link(cutter)
            cutter.parent = self.root
            cutter.hide_render = True
            cutter.display_type = "WIRE"
            mod = ob.modifiers.new(f"cut{k}", "BOOLEAN")
            mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, "EXACT"
        if bevel > 0:
            mod = ob.modifiers.new("bevel", "BEVEL")
            mod.width, mod.segments, mod.limit_method, mod.angle_limit = bevel, segments, "ANGLE", math.radians(40)
            mod.harden_normals = True
        if smooth or bevel > 0:
            for p in me.polygons:
                p.use_smooth = True
            if not smooth:
                pass
        if self._group is None:
            self.groups.append({"id": "all", "title": "全部", "lift": [0, 0, 0]}) if not any(g["id"] == "all" for g in self.groups) else None
        self.objs.append({"ob": ob, "group": (self._group or {"id": "all"})["id"], "mat": mat, "born": max(1, len(self.steps)), "dies": until, "boxes": boxes if not self._cut else None})
        return ob

    def _finer(self, ob, me):
        """圆的东西有两份：导出给网页转动的那一份要小，出图的这一份要圆，边上看不出棱角。只在渲染的时候换上。"""
        me.materials.append(ob.data.materials[0])
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
        self.objs[-1]["fine"] = me
        return ob

    def _box_mesh(self, boxes):
        n = len(boxes)
        B = np.asarray(boxes, dtype=np.float64).reshape(n, 6).copy()
        lo, hi = np.minimum(B[:, :3], B[:, 3:]), np.maximum(B[:, :3], B[:, 3:])
        lo[:, 2] *= self.zscale
        hi[:, 2] *= self.zscale
        c = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0], [0, 0, 1], [1, 0, 1], [0, 1, 1], [1, 1, 1]], dtype=np.float64)
        V = (lo[:, None, :] + (hi - lo)[:, None, :] * c[None]).reshape(-1, 3)
        F = np.array([[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]])
        F = (F[None] + 8 * np.arange(n)[:, None, None]).reshape(-1, 4)
        me = bpy.data.meshes.new("boxes")
        me.from_pydata(V.tolist(), [], F.tolist())
        return me

    def box(self, mat: str, a, b, *, bevel: float | None = None, name: str = "", until: int | None = None, tint=None, alpha=None):
        """长方体。bevel：棱磨圆多少，不写就取最短边的 5%。"""
        return self.boxes(mat, [(*a, *b)], bevel=bevel, name=name, until=until, tint=tint, alpha=alpha)

    def boxes(self, mat: str, boxes, *, bevel: float | None = None, name: str = "", until: int | None = None, tint=None, alpha=None):
        """一次造很多长方体（同一种材料），每个是 (x0, y0, z0, x1, y1, z1)。版图里几千个图形就用它。"""
        boxes = [tuple(map(float, b)) for b in boxes]
        if not boxes:
            return None
        if bevel is None:
            small = min(min(abs(b[3] - b[0]), abs(b[4] - b[1]), abs(b[5] - b[2]) * self.zscale) for b in boxes[:4000])
            bevel = small * 0.05
        return self._add(self._box_mesh(boxes), mat, name, until, bevel, tint, alpha, False, boxes=boxes)

    def prism(self, mat: str, pts, z0: float, z1: float, *, holes=(), bevel: float | None = None, name: str = "", until: int | None = None, tint=None, alpha=None):
        """把一个多边形（xy 平面上的点列表）从 z0 拉到 z1。holes：里面的洞，也是点列表。"""
        z0, z1 = sorted((z0 * self.zscale, z1 * self.zscale))
        bm = bmesh.new()

        def ring(p, z):
            vs = [bm.verts.new((x, y, z)) for x, y in p]
            return vs, [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
        loops = [list(pts), *[list(h) for h in holes]]
        lo, hi = [ring(p, z0) for p in loops], [ring(p, z1) for p in loops]
        for (va, _), (vb, _) in zip(lo, hi):
            for i in range(len(va)):
                j = (i + 1) % len(va)
                bm.faces.new((va[i], va[j], vb[j], vb[i]))
        for side in (lo, hi):
            bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=True, edges=[e for _, es in side for e in es])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("prism")
        bm.to_mesh(me)
        bm.free()
        if bevel is None:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            bevel = 0.03 * min(max(xs) - min(xs), max(ys) - min(ys), z1 - z0)
        return self._add(me, mat, name, until, bevel, tint, alpha, False)

    def cyl(self, mat: str, center, r: float, z0: float, z1: float, *, r2: float | None = None, axis: str = "z", segments: int = 64, bevel: float | None = None,
            name: str = "", until: int | None = None, tint=None, alpha=None):
        """圆柱（r2 不同就是圆台）。center 是另外两个坐标；axis 是轴的方向。"""
        r2 = r if r2 is None else r2
        z0, z1 = (z0 * self.zscale, z1 * self.zscale) if axis == "z" else (z0, z1)
        mid = (z0 + z1) / 2
        rot = {"z": Matrix(), "x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(-math.pi / 2, 4, "X")}[axis]
        pos = {"z": (center[0], center[1], mid), "x": (mid, center[0], center[1] * self.zscale), "y": (center[0], mid, center[1] * self.zscale)}[axis]

        def make(n):
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=n, radius1=r, radius2=r2, depth=abs(z1 - z0))
            bmesh.ops.transform(bm, matrix=Matrix.Translation(pos) @ rot, verts=bm.verts)
            me = bpy.data.meshes.new("cyl")
            bm.to_mesh(me)
            bm.free()
            return me
        ob = self._add(make(segments), mat, name, until, 0.04 * min(r, abs(z1 - z0)) if bevel is None else bevel, tint, alpha, False)
        return ob if segments < 12 else self._finer(ob, make(max(144, 2 * segments)))           # 六角柱就是六角柱

    def ball(self, mat: str, center, r: float, *, squash: float = 1.0, detail: int = 4, name: str = "", until: int | None = None, tint=None, alpha=None):
        return self.balls(mat, [center], r, squash=squash, detail=detail, name=name, until=until, tint=tint, alpha=alpha)

    def balls(self, mat: str, centers, r: float, *, squash: float = 1.0, detail: int = 3, name: str = "", until: int | None = None, tint=None, alpha=None):
        """很多一样大的球。squash：压扁到几成高（焊球）。"""
        bm = bmesh.new()
        for x, y, z in centers:
            bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=r, matrix=Matrix.Translation((x, y, z * self.zscale)) @ Matrix.Diagonal((1, 1, squash, 1)))
        me = bpy.data.meshes.new("balls")
        bm.to_mesh(me)
        bm.free()
        ob, n = self._add(me, mat, name, until, 0, tint, alpha, True), len(list(centers))
        fine = max((d for d in range(detail, 7) if d <= detail + 3 and n * 20 * 4 ** (d - 1) <= 3e6), default=detail)
        return self._finer(ob, self._many(centers, r, squash, fine)) if fine > detail else ob

    def _many(self, centers, r: float, squash: float, detail: int):
        """造一只球，再整批搬到每个位置：几百万个三角形也只要一两秒。"""
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=r)
        bm.verts.index_update()
        V, F = np.array([v.co[:] for v in bm.verts]) * (1, 1, squash), np.array([[v.index for v in f.verts] for f in bm.faces])
        bm.free()
        C = np.array([(x, y, z * self.zscale) for x, y, z in centers], dtype=np.float64)
        n, nv, nf = len(C), len(V), len(F)
        me = bpy.data.meshes.new("balls")
        me.vertices.add(n * nv)
        me.loops.add(n * nf * 3)
        me.polygons.add(n * nf)
        me.vertices.foreach_set("co", (C[:, None, :] + V[None]).reshape(-1).astype(np.float32))
        me.loops.foreach_set("vertex_index", (F[None] + nv * np.arange(n)[:, None, None]).reshape(-1).astype(np.int32))
        me.polygons.foreach_set("loop_start", np.arange(0, n * nf * 3, 3, dtype=np.int32))
        me.update(calc_edges=True)
        return me

    def tube(self, mat: str, points, r, *, name: str = "", until: int | None = None, tint=None, alpha=None, smooth: bool = True, sides: int = 6):
        """沿着一串点走的圆管：键合线、探针、管子。r：半径，一个数，或者每个点一个。smooth：点与点之间走光滑的曲线。"""
        rs = [float(v) for v in r] if hasattr(r, "__len__") else [float(r)] * len(points)
        if len(rs) != len(points):
            raise SystemExit(f"tube：{len(points)} 个点，却有 {len(rs)} 个半径")
        pts = [(x, y, z * self.zscale) for x, y, z in points]

        def make(around, along):
            cu = bpy.data.curves.new("tube", "CURVE")
            cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", max(rs), around, True
            sp = cu.splines.new("NURBS" if smooth and len(pts) > 2 else "POLY")
            sp.points.add(len(pts) - 1)
            for p, q, w in zip(sp.points, pts, rs):
                p.co, p.radius = (*q, 1), w / max(rs)
            if sp.type == "NURBS":
                sp.order_u, sp.use_endpoint_u, sp.resolution_u = min(4, len(pts)), True, along
            tmp = bpy.data.objects.new("tube", cu)
            self.sc.collection.objects.link(tmp)
            me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(tmp)
            return me
        ob = self._add(make(sides, 12), mat, name, until, 0, tint, alpha, True)
        return self._finer(ob, make(min(16, max(8, 2 * sides)), 24)) if sides < 16 else ob

    def mesh(self, mat: str, verts, faces, *, smooth: bool = False, bevel: float = 0, name: str = "", until: int | None = None, tint=None, alpha=None):
        """自己给顶点和面。"""
        me = bpy.data.meshes.new(name or "mesh")
        me.from_pydata([(x, y, z * self.zscale) for x, y, z in verts], [], faces)
        me.validate()
        return self._add(me, mat, name, until, bevel, tint, alpha, smooth)

    def text(self, mat: str, s: str, at, size: float, *, depth: float = 0.0, rot=(0, 0, 0), align: str = "CENTER", name: str = "", until: int | None = None):
        """刻在东西上的字（芯片的标记、丝印），只用拉丁字母和数字。rot 是角度。"""
        cu = bpy.data.curves.new("text", "FONT")
        cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = s, size, depth, align, "CENTER"
        tmp = bpy.data.objects.new("text", cu)
        self.sc.collection.objects.link(tmp)
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(tmp)
        me.transform(Matrix.Translation((at[0], at[1], at[2] * self.zscale)) @ Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") @ Matrix.Rotation(math.radians(rot[0]), 4, "X"))
        return self._add(me, mat, name, until, 0, None, None, False)

    def load(self, path: str, *, scale: float = 1.0, at=(0, 0, 0), rot=(0, 0, 0), mats: dict | None = None, skip=(), ratio: float = 1.0, name: str = "", until: int | None = None) -> list[str]:
        """读进现成的模型（.glb .gltf .obj .stl .ply，比如 KiCad 导出的电路板），按材料拆成几块，放进当前这一组。
        mats：{材料名里的一段: 这里的材料名}，对不上的保留文件里的颜色；skip：物体名或材料名里有这些字的不要；ratio < 1：减面到几成。返回见到的材料名。"""
        before = set(bpy.data.objects)
        ext = path.rsplit(".", 1)[-1].lower()
        if ext in ("glb", "gltf"):
            bpy.ops.import_scene.gltf(filepath=path)
        else:
            {"obj": bpy.ops.wm.obj_import, "stl": bpy.ops.wm.stl_import, "ply": bpy.ops.wm.ply_import}[ext](filepath=path)
        bpy.context.view_layer.update()
        new = [o for o in bpy.data.objects if o not in before]
        M = Matrix.Translation(at) @ Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") @ Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Scale(scale, 4)
        pile: dict = {}                                # 材料 -> (顶点, 面)
        seen = set()
        for o in new:
            if o.type != "MESH" or any(k.lower() in o.name.lower() for k in skip):
                continue
            me, W = o.data, M @ o.matrix_world
            co = np.empty(len(me.vertices) * 3, dtype=np.float32)
            me.vertices.foreach_get("co", co)
            V = np.c_[co.reshape(-1, 3), np.ones(len(me.vertices))] @ np.array(W).T
            for slot in range(max(1, len(me.materials))):
                m = me.materials[slot] if me.materials else None
                label = m.name if m else "none"
                seen.add(label)
                if any(k.lower() in label.lower() for k in skip):
                    continue
                faces = [tuple(f.vertices) for f in me.polygons if f.material_index == slot]
                if not faces:
                    continue
                hit = next((v for k, v in (mats or {}).items() if k.lower() in label.lower()), None)
                tint = None
                if hit is None:
                    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m and m.node_tree else None
                    c = b.inputs["Base Color"].default_value if b else (0.6, 0.6, 0.6, 1)
                    metal = b.inputs["Metallic"].default_value if b else 0
                    srgb = [12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055 for v in c[:3]]
                    tint, hit = "#" + "".join(f"{min(255, max(0, round(v * 255))):02x}" for v in srgb), "steel" if metal > 0.5 else "whiteplastic"
                vs, fs = pile.setdefault((hit, tint), ([], []))
                used = sorted({i for f in faces for i in f})
                idx = {i: len(vs) + k for k, i in enumerate(used)}
                vs += V[used, :3].tolist()
                fs += [tuple(idx[i] for i in f) for f in faces]
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
        for (mat, tint), (vs, fs) in pile.items():
            me = bpy.data.meshes.new(name or "loaded")
            me.from_pydata([(x, y, z * self.zscale) for x, y, z in vs], [], fs)
            me.validate()
            ob = self._add(me, mat, name, until, 0, tint, None, False)
            if ratio < 1:
                mod = ob.modifiers.new("less", "DECIMATE")
                mod.ratio = ratio
        return sorted(seen)

    # ───────── 文字和尺寸（叠加在网页上，不画进图里）─────────
    def label(self, text: str, at, *, sub: str = "", side: str = "", steps=None) -> None:
        """side：L 左 R 右 T 上 B 下，不写就看指着的点在哪半边。steps：(从第几步, 到第几步)。"""
        a = len(self.steps) or 1
        self.labels.append({"t": text, "sub": sub, "at": [at[0], at[1], at[2] * self.zscale], "side": side, "steps": list(steps) if steps else [a, 10 ** 6], "group": (self._group or {"id": ""})["id"]})

    def dim(self, text: str, a, b, *, off: float = 14, steps=None) -> None:
        """尺寸线：从 a 到 b，文字写在中间。off：离开多少像素。"""
        k = len(self.steps) or 1
        z = self.zscale
        self.dims.append({"t": text, "a": [a[0], a[1], a[2] * z], "b": [b[0], b[1], b[2] * z], "off": off, "steps": list(steps) if steps else [k, 10 ** 6]})

    # ───────── 灯光、相机、渲染 ─────────
    def _bounds(self):
        dg = bpy.context.evaluated_depsgraph_get()
        P = []
        for o in self.objs:
            e = o["ob"].evaluated_get(dg)
            P += [o["ob"].matrix_world @ Vector(c) for c in e.bound_box]
        A = np.array([p[:] for p in P])
        return A.min(0), A.max(0), P

    def _studio(self) -> None:
        sc = self.sc
        w = bpy.data.worlds.new("world")
        sc.world = w
        w.use_nodes = True
        nt = w.node_tree
        bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
        geo, sep, ramp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(geo.outputs["Generated"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], ramp.inputs[0])
        nt.links.new(ramp.outputs[0], bg.inputs[0])
        cr = ramp.color_ramp                          # 金属要有东西可以反射：下暗上亮，地平线附近一道亮边
        cr.elements[0].position, cr.elements[0].color = 0.0, (0.16, 0.18, 0.21, 1)
        cr.elements[1].position, cr.elements[1].color = 1.0, (0.92, 0.96, 1.0, 1)
        for pos, v in ((0.44, 0.34), (0.52, 0.80), (0.62, 0.50)):
            e = cr.elements.new(pos)
            e.color = (v, v * 1.02, v * 1.06, 1)
        bg.inputs[1].default_value = 0.62
        cam = self.sc.camera
        R = cam.matrix_world.to_3x3()
        right, up, back = R @ Vector((1, 0, 0)), R @ Vector((0, 1, 0)), R @ Vector((0, 0, 1))
        flat = Vector((back.x, back.y, 0)).normalized() if abs(back.z) < 0.999 else -up
        for d, power, sx, sy in ((-right * 8 + Vector((0, 0, 11)) + flat * 3, 1500, 7, 7),       # 主光：左上，大而软
                                 (right * 10 + Vector((0, 0, 4)) + flat * 2, 260, 5, 9),          # 右侧补光
                                 (-flat * 10 + Vector((0, 0, 8)) + right * 4, 750, 9, 2.5)):       # 背后一条轮廓光
            L = bpy.data.lights.new("area", "AREA")
            L.energy, L.shape, L.size, L.size_y = power, "RECTANGLE", sx, sy
            ob = bpy.data.objects.new("area", L)
            ob.location = d
            ob.rotation_euler = (-Vector(d)).to_track_quat("-Z", "Y").to_euler()
            sc.collection.objects.link(ob)

    def _camera(self):
        """东西先缩放到 10 个单位左右，再算相机放多远：二分法找到刚好装得下的距离，然后把画面居中。"""
        lo, hi, _ = self._bounds()
        span = float(max(hi - lo))
        self.k = 10.0 / span
        c = (lo + hi) / 2
        self.root.scale = (self.k,) * 3
        self.root.location = (-c[0] * self.k, -c[1] * self.k, -c[2] * self.k)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        if self.fit:
            a, b = self.fit
            P = [self.root.matrix_world @ Vector((x, y, z * self.zscale)) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]
        else:
            P = []
            for o in self.objs:
                P += [o["ob"].matrix_world @ Vector(q) for q in o["ob"].evaluated_get(dg).bound_box]
        az, el = math.radians(self.azim), math.radians(self.elev)
        back = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
        self.sc.collection.objects.link(cam)
        self.sc.camera = cam
        cam.data.lens, cam.data.clip_end = self.lens, 5000
        q = (-back).to_track_quat("-Z", "Y")
        cam.rotation_euler = q.to_euler()
        inv = q.to_matrix().transposed()
        Q = np.array([(inv @ p)[:] for p in P])         # 相机坐标：x 右，y 上，z 向后
        W, H = self.size
        half = cam.data.sensor_width / 2 / self.lens
        hx, hy = (half, half * H / W) if W >= H else (half * W / H, half)
        hx, hy = hx * (1 - 2 * self.margin), hy * (1 - 2 * self.margin)
        if self.ortho:
            cam.data.type = "ORTHO"
            ox, oy = (Q[:, 0].min() + Q[:, 0].max()) / 2, (Q[:, 1].min() + Q[:, 1].max()) / 2
            need = max((Q[:, 0].max() - Q[:, 0].min()), (Q[:, 1].max() - Q[:, 1].min()) * W / H) / (1 - 2 * self.margin)
            cam.data.ortho_scale = need if W >= H else need * H / W
            dist = 60.0
        else:
            ox = oy = 0.0
            dist = 40.0
            for _ in range(40):                       # 轮流求距离和画面中心，很快就稳定
                d = dist - Q[:, 2]
                x0, x1 = ((Q[:, 0] - ox) / d).min(), ((Q[:, 0] - ox) / d).max()
                y0, y1 = ((Q[:, 1] - oy) / d).min(), ((Q[:, 1] - oy) / d).max()
                ox += (x0 + x1) / 2 * dist
                oy += (y0 + y1) / 2 * dist
                dist *= max((x1 - x0) / 2 / hx, (y1 - y0) / 2 / hy)
                dist = max(dist, Q[:, 2].max() + 0.5)
        cam.location = q @ Vector((ox, oy, dist))
        self._wide, self._edge = (cam.data.ortho_scale, cam.data.ortho_scale / 2) if self.ortho else (self.lens, half)
        bpy.context.view_layer.update()

    # ───────── 凑近看的步骤 ─────────
    def _plane(self, P):
        """场景里的点投到离相机 1 个单位的平面上（平行投影就是相机坐标的 x、y）。"""
        P = np.asarray(P, dtype=np.float64).reshape(-1, 3)
        Q = np.c_[P, np.ones(len(P))] @ np.array(self.sc.camera.matrix_world.inverted() @ self.root.matrix_world).T
        return Q[:, :2] if self.ortho else Q[:, :2] / -Q[:, 2:3]

    def _extent(self):
        """看全貌的那些步骤里，东西在画面上占多大：拿每个顶点来量。"""
        plain = [k for k, s in enumerate(self.steps, 1) if "near" not in s]
        dg, lo, hi = bpy.context.evaluated_depsgraph_get(), np.full(2, 1e9), np.full(2, -1e9)
        for o in self.objs:
            if any(o["born"] <= k and (o["dies"] is None or k <= o["dies"]) for k in plain):
                me = o["ob"].evaluated_get(dg).data
                co = np.empty(len(me.vertices) * 3, dtype=np.float32)
                me.vertices.foreach_get("co", co)
                if len(co):
                    q = self._plane(co)
                    lo, hi = np.minimum(lo, q.min(0)), np.maximum(hi, q.max(0))
        W, H = self.size
        top = np.array([1, H / W] if W >= H else [W / H, 1]) * self._edge
        return np.maximum(lo, -top), np.minimum(hi, top)

    def _aim(self, k: int | None):
        """第 k 步的镜头（None：看全貌的）。凑近时相机站着不动，换一支更长的镜头，再把画面挪到那里：谁挡住谁，都和总图一致。返回它是总图里的哪一块。"""
        cam, near = self.sc.camera.data, self.steps[k - 1].get("near") if k and self.steps else None
        m, c, ext = 1.0, np.zeros(2), np.zeros(2)
        if near:
            a, b = near
            q = self._plane([(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])])
            c, r, ext = (q.min(0) + q.max(0)) / 2, (q.max(0) - q.min(0)) / 2, (self._ext[1] - self._ext[0]) / 2
            m = max(1.0, 0.94 * float(min(ext / np.maximum(r, 1e-9))))
        if self.ortho:
            cam.ortho_scale = self._wide / m
            cam.shift_x, cam.shift_y = (float(v) / cam.ortho_scale for v in c)
        else:
            cam.lens = self._wide * m
            cam.shift_x, cam.shift_y = (float(v) * cam.lens / cam.sensor_width for v in c)
        bpy.context.view_layer.update()
        return [*(c - ext / m), *(c + ext / m)] if near else None

    def _closer(self) -> None:
        """每个凑近看的步骤：文字和尺寸线在它的画面里落在哪里，它在总图里又是哪一块。"""
        for k, s in enumerate(self.steps, 1):
            if "near" not in s:
                continue
            u0, v0, u1, v1 = self._aim(k)
            for q in self.labels:
                if q["steps"][0] <= k <= q["steps"][1]:
                    q.setdefault("pn", {})[str(k)] = self._uv(q["at"])
            for q in self.dims:
                if q["steps"][0] <= k <= q["steps"][1]:
                    q.setdefault("pn", {})[str(k)] = [self._uv(q["a"]), self._uv(q["b"])]
            self._aim(None)
            cam = self.sc.camera
            a, b = (world_to_camera_view(self.sc, cam, cam.matrix_world @ Vector((u, v, -1))) for u, v in ((u0, v0), (u1, v1)))
            s["frame"] = [round(a.x, 5), round(1 - b.y, 5), round(b.x, 5), round(1 - a.y, 5)]

    def _own_labels(self) -> None:
        """没有写在哪一组里的文字：归给离它指的那一点最近的东西（一样近就给小的），拆开模型时跟着那一组走。"""
        for q in self.labels:
            if q["group"]:
                continue
            p, best = Vector(q["at"]), None
            for o in self.objs:
                B = np.array([c[:] for c in o["ob"].bound_box])
                a, b = B.min(0), B.max(0)
                far = float(np.linalg.norm(np.maximum(0, np.maximum(a - np.array(p), np.array(p) - b))))
                key = (round(far / (float((b - a).max()) + 1e-9), 3), float(np.prod(b - a + 1e-9)))
                if best is None or key < best[0]:
                    best = (key, o["group"])
            q["group"] = best[1] if best else ""

    def _show(self, step: int) -> None:
        for o in self.objs:
            o["ob"].hide_render = not (o["born"] <= step and (o["dies"] is None or step <= o["dies"]))

    def _uv(self, p):
        q = world_to_camera_view(self.sc, self.sc.camera, self.root.matrix_world @ Vector(p))
        return [round(q.x, 5), round(1 - q.y, 5)]

    def done(self) -> None:
        bpy.context.view_layer.update()
        self._camera()
        self._studio()
        sc, opt = self.sc, self.opt
        lo, hi, _ = self._bounds()
        if self.shadow:
            me = bpy.data.meshes.new("floor")
            z, r = float(lo[2]) - 0.004, 60
            me.from_pydata([(-r, -r, z), (r, -r, z), (r, r, z), (-r, r, z)], [], [(0, 1, 2, 3)])
            fl = bpy.data.objects.new("floor", me)
            sc.collection.objects.link(fl)
            fl.is_shadow_catcher = True
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):      # 有哪种显卡就用哪种，没有就用处理器
            try:
                prefs.compute_device_type = kind
                prefs.refresh_devices()
            except (TypeError, ValueError):
                continue
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                sc.cycles.device = "GPU"
                break
        r = sc.render
        r.engine = "CYCLES"
        sc.cycles.samples = opt.get("samples", 256)
        sc.cycles.use_denoising = True
        sc.cycles.seed = 1
        sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = 8, 24
        r.film_transparent = True
        r.resolution_x, r.resolution_y = self.size
        r.resolution_percentage = opt.get("percent", 100)
        for name in ("Khronos PBR Neutral", "Standard"):
            try:
                sc.view_settings.view_transform = name
                break
            except TypeError:
                continue
        sc.view_settings.exposure = self.exposure
        r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"
        self._own_labels()
        out, frames = opt["out"], []
        n = len(self.steps) or 1
        if any("near" in s for s in self.steps):
            if all("near" in s for s in self.steps):
                raise SystemExit("至少要有一步是看全貌的（不写 near）")
            self._ext = self._extent()
            self._closer()
        round_ones = [(o, o["ob"].data) for o in self.objs if "fine" in o]
        for o, _ in round_ones:
            o["ob"].data = o["fine"]
        for k in range(1, n + 1):
            if opt.get("only") and k not in opt["only"]:
                continue
            self._show(k)
            self._aim(k)
            r.filepath = f"{out}-{k}.png"
            if not opt.get("dry"):
                bpy.ops.render.render(write_still=True)
            frames.append(k)
        for o, small in round_ones:
            o["ob"].data = small
        self._aim(None)
        info = {"size": list(self.size), "steps": self.steps, "frames": frames, "groups": self.groups,
                "labels": [{**{k: v for k, v in q.items() if k != "at"}, "p": self._uv(q["at"]), "at": q["at"]} for q in self.labels],
                "dims": [{"t": q["t"], "p": self._uv(q["a"]), "q": self._uv(q["b"]), "off": q["off"], "steps": q["steps"], **({"pn": q["pn"]} if "pn" in q else {})} for q in self.dims]}
        if opt.get("mesh"):
            info["mesh"] = self._export(f"{out}.bin")
        with open(f"{out}.json", "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False)
        print("KIT done", n, "frames", flush=True)

    # ───────── 导出给网页查看器 ─────────
    def _export(self, path: str) -> dict:
        """每个（组、材料、出现的步骤）一段：长方体直接存六个数，别的存三角形。坐标量化成 16 位。"""
        dg = bpy.context.evaluated_depsgraph_get()
        lo = np.array([1e30] * 3)
        hi = -lo
        items = []
        for o in self.objs:
            ob = o["ob"]
            if o["boxes"] is not None and len(o["boxes"]) >= 1:
                B = np.array(o["boxes"], dtype=np.float64)
                B[:, [2, 5]] *= self.zscale
                a, b = np.minimum(B[:, :3], B[:, 3:]), np.maximum(B[:, :3], B[:, 3:])
                items.append((o, "box", a, b, None))
                lo, hi = np.minimum(lo, a.min(0)), np.maximum(hi, b.max(0))
                continue
            for m in list(ob.modifiers):               # 查看器里不要倒角，少一半以上的三角形；有布尔运算的保留
                if m.type == "BEVEL" and len(ob.data.vertices) > 400:
                    m.show_viewport = False
            dg.update()
            me = ob.evaluated_get(dg).to_mesh()
            me.calc_loop_triangles()
            nt = len(me.loop_triangles)
            loops = np.empty(nt * 3, dtype=np.int32)
            me.loop_triangles.foreach_get("loops", loops)
            vi = np.empty(len(me.loops), dtype=np.int32)
            me.loops.foreach_get("vertex_index", vi)
            co = np.empty(len(me.vertices) * 3, dtype=np.float32)
            me.vertices.foreach_get("co", co)
            nor = np.empty(len(me.loops) * 3, dtype=np.float32)
            me.corner_normals.foreach_get("vector", nor)
            P, N = co.reshape(-1, 3)[vi[loops]], nor.reshape(-1, 3)[loops]
            items.append((o, "tri", P.astype(np.float64), N, None))
            if nt:
                lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
            ob.evaluated_get(dg).to_mesh_clear()
        span = float((hi - lo).max())
        q = lambda A: np.clip(np.round((A - lo) / span * 65535), 0, 65535).astype(np.uint16)       # noqa: E731
        parts, blob = {}, bytearray()
        for o, kind, A, B, _ in items:
            m = o["ob"].data.materials[0]
            key = (o["group"], tuple(round(v, 4) for v in m["kit"]), o["born"], o["dies"] or 0, kind)
            parts.setdefault(key, []).append((A, B))
        table = []
        for (group, mat, born, dies, kind), chunk in parts.items():
            if kind == "box":
                rows = np.concatenate([np.concatenate([q(a), q(b)], axis=1) for a, b in chunk])
                rec = {"n": int(len(rows)), "at": len(blob)}
                blob += rows.astype("<u2").tobytes()
            else:
                P = np.concatenate([q(p) for p, _ in chunk])
                N = np.concatenate([n for _, n in chunk])
                n8 = np.clip(np.round(N * 127), -127, 127).astype(np.int8)
                key8 = np.concatenate([P.view(np.uint8).reshape(len(P), 6), n8.view(np.uint8).reshape(len(P), 3)], axis=1)
                _, first, inv = np.unique(key8, axis=0, return_index=True, return_inverse=True)
                inv = inv.reshape(-1)
                rec = {"nv": int(len(first)), "ni": int(len(inv)), "at": len(blob)}
                blob += P[first].astype("<u2").tobytes() + n8[first].tobytes()
                blob += b"\0" * (-len(blob) % 4)
                rec["idx"] = len(blob)
                rec["w"] = 2 if len(first) < 65536 else 4
                blob += inv.astype("<u2" if rec["w"] == 2 else "<u4").tobytes()
            blob += b"\0" * (-len(blob) % 4)
            table.append({"g": group, "m": [round(v, 4) for v in mat], "s": [born, dies], "k": kind, **rec})
        with open(path, "wb") as f:
            f.write(blob)
        cam = self.sc.camera
        return {"parts": table, "lo": lo.tolist(), "span": span, "azim": self.azim, "elev": self.elev, "bytes": len(blob),
                "tris": int(sum(r.get("ni", 0) // 3 + 12 * r.get("n", 0) for r in table)), "lens": cam.data.lens}
