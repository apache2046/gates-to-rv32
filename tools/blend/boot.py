"""Blender 启动以后先运行这个文件：把场景库和课程工具放进搜索路径，再运行场景。参数在 -- 后面：场景文件、课程根目录、选项（JSON）。"""
import runpy
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)
scene, root = sys.argv[sys.argv.index("--") + 1:][:2]
sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(root) / "tools"), str(Path(scene).resolve().parent)]
runpy.run_path(scene, run_name="__main__")
