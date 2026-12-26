"""在 Blender 里运行：几张同样大小的透明底 PNG，按它们合起来的内容裁掉四周的空白，存成 WebP。参数：-- 后面一段 JSON（src、dst、json、near）。
near 标出哪几张是凑近看的：它们不参加算大小，裁成和别的一样大的一块，正中间对着画面正中间。"""
import json
import sys

import bpy
import numpy as np

opt = json.loads(sys.argv[sys.argv.index("--") + 1])
sc = bpy.context.scene
box, pics = None, []
near = opt.get("near") or [False] * len(opt["src"])
if all(near):
    near = [False] * len(near)
for p, nr in zip(opt["src"], near):
    im = bpy.data.images.load(p)
    im.colorspace_settings.name = "Non-Color"          # 只搬像素，不做颜色换算
    w, h = im.size
    a = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    dark = (a[:, :, :3].max(2) < 0.02) & (a[:, :, 3] < 0.995)       # 只有影子的像素：又黑又透。黑色的塑料也黑，可是不透
    ys, xs = np.nonzero((a[:, :, 3] > 0.02) & ~dark)    # 画面按东西本身来裁，影子不算
    b = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    if not nr:
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    pics.append((a, dark, nr))
bx0, by0, bx1, by1 = box
m = 0.10 * max(bx1 - bx0, by1 - by0)                   # 四周留一圈，影子在这一圈里淡出
x0, y0, x1, y1 = (int(v) for v in (max(0, bx0 - m), max(0, by0 - m), min(w, bx1 + m), min(h, by1 + m)))
X, Y = np.arange(w), np.arange(h)
fx = 1 - np.clip(np.maximum((bx0 - X) / max(1, bx0 - x0), (X - bx1 + 1) / max(1, x1 - bx1)), 0, 1)
fy = 1 - np.clip(np.maximum((by0 - Y) / max(1, by0 - y0), (Y - by1 + 1) / max(1, y1 - by1)), 0, 1)
far = np.sqrt(np.clip((1 - fx)[None, :] ** 2 + (1 - fy)[:, None] ** 2, 0, 1))     # 离开东西多远：0 贴着，1 到了画面的边；角上按圆弧算
fade = np.clip(1 - far, 0, 1) ** 1.6
sx, sy = round(w / 2 - (bx0 + bx1) / 2), round(h / 2 - (by0 + by1) / 2)      # 凑近看的图：东西的外框挪到画面正中间
for a, dark, nr in pics:                               # 又淡又宽的影子去掉，留下贴着东西的一块
    al = a[:, :, 3]
    al[dark] = (np.clip((al - 0.16) / 0.84, 0, 1) * 0.9 * (1 if nr else fade))[dark]
    if nr:                                             # 外框以外的页面上看不见，不存
        keep = np.zeros_like(al)
        keep[max(0, by0 + sy - 2):by1 + sy + 2, max(0, bx0 + sx - 2):bx1 + sx + 2] = 1
        a *= keep[:, :, None]
sc.render.image_settings.file_format, sc.render.image_settings.color_mode, sc.render.image_settings.quality = "WEBP", "RGBA", 88
sc.view_settings.view_transform = "Raw" if "Raw" in [v.name for v in type(sc.view_settings).bl_rna.properties["view_transform"].enum_items] else "Standard"
for (a, _, nr), dst in zip(pics, opt["dst"]):
    if nr:
        c = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.float32)
        u0, v0, u1, v1 = max(0, x0 + sx), max(0, y0 + sy), min(w, x1 + sx), min(h, y1 + sy)
        c[v0 - y0 - sy:v1 - y0 - sy, u0 - x0 - sx:u1 - x0 - sx] = a[v0:v1, u0:u1]
    else:
        c = a[y0:y1, x0:x1].copy()
    im = bpy.data.images.new("out", x1 - x0, y1 - y0, alpha=True, float_buffer=False)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "STRAIGHT"
    im.pixels.foreach_set(c.ravel())
    im.filepath_raw, im.file_format = dst, "WEBP"
    im.save(filepath=dst, quality=88)
with open(opt["json"], "w", encoding="utf-8") as f:
    json.dump({"w": int(x1 - x0), "h": int(y1 - y0), "obj": [float((bx0 - x0) / (x1 - x0)), float((y1 - by1) / (y1 - y0)), float((bx1 - x0) / (x1 - x0)), float((y1 - by0) / (y1 - y0))],
               "uvn": [float((x0 + sx) / w), float(1 - (y1 + sy) / h), float((x1 + sx) / w), float(1 - (y0 + sy) / h)],
               "uv": [float(x0 / w), float(1 - y1 / h), float(x1 / w), float(1 - y0 / h)]}, f)
