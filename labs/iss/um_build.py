"""把官方的 8 个乘除法测试（rv32um）编译成小地图用的样子，写进 um/。平时不用运行：um/ 里是现成的。

    python3 um_build.py            需要 RISC-V GCC（python3 tools/setup_riscv.py 安装）
    python3 um_build.py --check    重新编译一遍，和 um/ 逐字节比较

源文件和编译办法都来自 cpu/tests/（出处见那里的 SOURCE.txt），只是换成了小地图的启动代码：没有 CSR，用 ebreak 停机。
"""
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "cpu" / "tests"))
import build  # noqa: E402  cpu/tests/build.py

names = sorted(f.stem for f in (build.HERE / "riscv-tests/isa/rv32um").glob("*.S"))
prefix = build.riscv_prefix() or sys.exit("没有找到 RISC-V 编译器；运行 python3 tools/setup_riscv.py 安装")
with tempfile.TemporaryDirectory(prefix="um-") as tmp:
    out = Path(tmp) / "hex"
    for n in names:
        build.build_one(f"small/rv32um/{n}", prefix, Path(tmp), out)
    made = sorted((out / "small/rv32um").iterdir())
    if "--check" in sys.argv:
        bad = [f.name for f in made if not (HERE / "um" / f.name).exists() or (HERE / "um" / f.name).read_bytes() != f.read_bytes()]
        sys.exit(f"FAIL  和 um/ 里的不同：{' '.join(bad)}" if bad else print(f"PASS  {len(made)} 个文件和重新编译的结果逐字节相同"))
    (HERE / "um").mkdir(exist_ok=True)
    for f in made:
        shutil.copyfile(f, HERE / "um" / f.name)
    print(f"写好了 {len(names)} 个测试：{' '.join(names)}")
