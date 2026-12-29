"""录下来的几份长结果：python3 runs.py 看状态；show NAME 打印；NAME 重录。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from record import Recorder  # noqa: E402

R = Recorder(__file__, {
    "layout": ("四道题布线以后的成绩", ["python3 -B layout.py show"], ["layout.py", "data/layout.json", "nets/*_0.v"]),
    "fight": ("两个单元推一根线，晶体管级仿真", ["python3 -B fight.py"], ["fight.py", "../../spice/spicelib.py"]),
    "resize": ("工具的网表只重新挑大小号，还能省多少", ["python3 -B resize.py"], ["resize.py", "rtl/*.sv", "../gate/tune.py", "../structure/toolside.py"]),
})
if __name__ == "__main__":
    R.main()
