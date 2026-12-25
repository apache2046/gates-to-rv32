"""gds 一章的生成器：嵌在页面里的版图查看器的数据；四个小实验的图。数字全部来自 asic/gds 里已经做完的运行。"""
import json

from genlib import GenError, data_block, gen, run

LAB = "asic/gds"


@gen("waits_for_layout")
def waits(pg, pos, kw, cap):
    """还等着版图结果的地方：构建时报错，免得漏掉。"""
    raise GenError("等版图：" + " ".join(pos))


@gen("gds_viewdata")
def viewdata(pg, pos, kw, cap):
    """计数器的版图，给部件 gdsview 用。"""
    f = "build/counter/view.json"
    res = run(f"make -s view D=counter JSON={f}", LAB, save=[f])
    obj = json.loads(res.files[f].read_text(encoding="utf-8"))
    if obj["name"] != "counter" or len(obj["insts"]) != 146:
        raise GenError(f"版图数据不对：{obj['name']}，{len(obj['insts'])} 个单元")
    return data_block("gdsview-data", obj)
