"""命令缓存还要看哪些文件：目录 → 它所在目录之外的源文件（glob，相对课程根目录）。

一条命令的输出只要和别的目录里的文件有关，就在这里登记；那些文件一变，页面里引用的输出会重新跑。
Makefile 里 include 的文件、命令和 Makefile 里点名的 tools/*.py 会自动算进去，不用写；目录里的 Python 程序自己 import 的 tools/*.py 要写。
"""

_ISS = ["iss/*.cpp", "iss/*.h"]
_CORE = ["cpu/common", "cpu/tb", "cpu/prog", "cpu/cpu.mk", "cpu/tests", "tools/rv*.py", *_ISS]
_SYS = ["cpu/common", "cpu/sys/rtl", "cpu/sys/tb", "cpu/sys/flow.py", "cpu/bench", "tools/rv*.py", "tools/asic.py"]
_SOC = ["cpu/common", "cpu/sys/rtl", "cpu/sys/tb", "soc/rtl", "soc/sw", "soc/sim", "soc/tb", "soc/bus/tb", "soc/Makefile", *_ISS]
_UART = ["labs/fsm/uart_tx.sv", "labs/fsmd/uart_rx.sv"]
_OOP = ["labs/oop/fifo.sv", "labs/oop/tb", "labs/oop/bugs"]
_HAND = ["asic/hand/lib", "tools/asic.py", "tools/gds.py", "tools/gds_read.py", "tools/libview.py", "tools/netcmp.py", "tools/netsta.py", "tools/pdks.py"]
_CPU = ["cpu/common", "cpu/trap/*.sv", "cpu/tb/synth_top.sv"]

DEPS: dict[str, list[str]] = {
    "labs/bpred": [*_SYS, "labs/mext"],
    "labs/cache1": [*_ISS, "cpu/bench"],
    "labs/cache2": [*_ISS, "cpu/bench", "labs/cache1/*.cpp", "labs/cache1/*.py", "labs/cache1/*.sv"],
    "labs/cdc": ["asic/spice/*.py", "tools/asic.py", "tools/cdccheck.py"],
    "labs/cext": [*_SYS, "labs/mext"],
    "labs/cocotb": [*_OOP, "labs/uvm/tmr.sv"],
    "labs/compose": [*_UART, "labs/stream/fifo.sv"],
    "labs/formulas": ["labs/cdc/*.sv"],
    "labs/fsmd": ["labs/fsm/uart_tx.sv", "labs/fsm/mutate.py", "tools/book/wave.py"],
    "labs/interview": ["tools/cdccheck.py"],
    "labs/isa": ["tools/rv*.py"],
    "labs/iss": ["tools/rv*.py", *_ISS, "labs/isa/*.s", "cpu/tests"],
    "labs/mext": [*_SYS, "cpu/sys/bugs", "labs/fsmd/divseq.sv", "labs/stream/fifo.sv"],
    "labs/muldiv": ["labs/alu/area.py"],
    "labs/stream": ["labs/fsm/*.sv", "labs/mem/res.py"],
    "labs/testbench": _UART,
    "labs/timing": ["labs/clocked/counter.sv"],
    "labs/uartcalc": [*_UART, "labs/fsmd/divseq.sv", "labs/fsmd/mulseq.sv", "labs/stream/*.sv"],
    "labs/uvm": _OOP,
    "cpu/bench": ["cpu/sys/rtl", "cpu/sys/tb", *_ISS],
    "cpu/single": _CORE,
    "cpu/multi": _CORE,
    "cpu/pipe": [*_CORE, "cpu/single/core_single.sv", "cpu/multi/*.sv", "tools/asic.py"],
    "cpu/trap": [*_CORE, "cpu/pipe/*.sv"],
    "cpu/zbb": [*_CORE, "cpu/trap/*.sv", "labs/alu/area.py"],
    "cpu/sys": ["cpu/common", "cpu/bench", "cpu/tb/fv.py", "cpu/tests", "tools/rv*.py", "tools/asic.py", "tools/setup_linux.py", *_ISS],
    "cpu/dual": [*_CORE, "cpu/bench"],
    "cpu/ooo": [*_CORE, "cpu/bench", "cpu/dual/*.py", "cpu/dual/*.sv", "cpu/dual/tb"],
    "cpu/perf": [*_CORE, *_SYS, "cpu/*/*.sv", "cpu/dual/tb", "cpu/ooo/tb", "cpu/ooo/fpga"],
    "cpu/others": [*_CORE, "cpu/bench"],
    "soc": _SOC,
    "soc/bus": ["soc/rtl", "soc/tb"],
    "soc/debug": _SOC,
    "soc/accel": _SOC,
    "soc/linux": _SOC,
    "fpga": _SOC,
    "fpga/board": [*_SOC, "fpga/cell/show.py"],
    "fpga/cell": ["fpga/chips/*.json", "fpga/style/tone.sv", "tools/fpga_view.py"],
    "fpga/fir": ["fpga/pnr/*.py", "fpga/pnr/Makefile", "fpga/soc/ecp5_big.sv", "tools/fpga_view.py"],
    "fpga/la": _SOC,
    "fpga/pnr": _SOC,
    "fpga/style": ["fpga/soc/ecp5_big.sv"],
    "fpga/soc": [*_SOC, "fpga/board/rtl", "fpga/style/flip.py"],
    "asic": ["cpu/common", "cpu/tb/synth_top.sv", "cpu/*/*.sv", "cpu/sys/rtl"],
    "asic/power": ["cpu/common", "cpu/tb/synth_top.sv", "cpu/*/*.sv", "cpu/prog", "asic/rtl", "tools/asic.py", "tools/rvasm.py"],
    "asic/dft": ["cpu/common", "cpu/trap/*.sv", "cpu/tests/hex/small/rv32ui", "tools/netcmp.py", "tools/asic.py"],
    "asic/sta": ["cpu/common", "cpu/trap/*.sv", "tools/asic.py"],
    "asic/gds": ["cpu/common", "cpu/trap/*.sv", "tools/gds.py"],
    "computer": ["soc/rtl", "soc/alt", "soc/bus/tb", "soc/sw/lib", "soc/sw/image.py", "cpu/common", "cpu/multi", "cpu/sys/rtl", "fpga/board/rtl", "src/widgets/computer_*.js"],
    "asic/chip": ["computer/pins.csv", "computer/rtl", "cpu/common", "cpu/sys/rtl", "soc/rtl", "asic/spice/xyplot.py", "tools/gds.py", "tools/pdks.py", "src/widgets/padring_*.js"],
    "pcb/bringup": ["pcb/flow/out/count4", "pcb/flow/lib/netlist.py", "pcb/g1/out", "pcb/si/*.py", "pcb/si/data", "computer/rtl", "computer/sim", "computer/pins.csv", "soc/sim/*.h", "asic/spice/xyplot.py", "src/widgets/bringup_*.js"],
    "pcb/layout": ["pcb/flow/lib", "pcb/flow/boards", "pcb/flow/view.py", "pcb/flow/out/count4", "pcb/flow/out/core", "pcb/g1/*.py", "pcb/g1/out", "src/widgets/pcblayout_*.js"],
    "pcb/basics": ["pcb/flow/out/count4", "pcb/flow/out/core", "src/widgets/pcb_*.js"],
    "pcb/si": ["asic/spice/xyplot.py", "src/widgets/si_*.js"],
    "asic/pdn": ["asic/spice/xyplot.py", "src/widgets/pdn_*.js"],
    "asic/pdk": ["asic/chip/drc.py", "tools/gds.py", "src/widgets/pdk_*.js"],
    "asic/analog": ["asic/spice/xyplot.py", "src/widgets/analog_*.js"],
    "asic/device": ["asic/spice/xyplot.py", "src/widgets/silicon_*.js"],
    "asic/package": ["asic/chip/pads.csv", "computer/pins.csv", "src/widgets/package_*.js"],
    "asic/advpkg": ["src/widgets/advpkg_*.js", "asic/chip/pads.csv"],
    "asic/node": ["asic/designs.txt", "cpu/common", "cpu/trap/*.sv", "cpu/tb/synth_top.sv", "asic/fab/litho1d.py", "tools/asic.py", "tools/pdks.py", "tools/libview.py"],
    "asic/cellib": ["asic/spice/*.py", "tools/gds_read.py", "tools/libview.py", "tools/pdks.py", "src/widgets/cells_*.js"],
    "asic/hand/lib": _HAND[1:],
    "asic/hand/gate": [*_HAND, *_CPU, "cpu/pipe/prog", "cpu/prog", "asic/sol/slimalu.sv", "src/widgets/handgate_*.js"],
    "asic/hand/structure": [*_HAND, *_CPU, "asic/hand/llm/read.py", "src/widgets/structure_*.js"],
    "asic/hand/cell": [*_HAND, "asic/hand/place/*.py", "asic/hand/place/rtl", "asic/designs.txt", "asic/pdk/deck.py", "asic/power/*.py", "asic/spice/*.py", "cpu/common", "src/widgets/handcell_*.js"],
    "asic/hand/place": [*_HAND, "asic/power/*.py", "asic/power/prog", "asic/power/tb", "cpu/common", "tools/gds_draw.py", "tools/gds_pics.py", "tools/gds_sim.py", "tools/rvasm.py", "src/widgets/handplace_*.js"],
    "asic/hand/llm": [*_HAND, "asic/hand/structure/*.py", "asic/hand/gate/tune.*", "asic/spice/spicelib.py", "asic/pdk/deck.py", "src/widgets/llmcraft_*.js"],
    "asic/hand/soc": [*_HAND, *_CPU, "asic/hand/gate/*.py", "asic/hand/gate/nets", "asic/hand/place/*.py", "asic/hand/structure/*.py", "asic/cells", "asic/gds/designs", "asic/power/*.py", "asic/power/prog", "asic/rtl/icg.sv", "cpu/tb",
                      "cpu/prog", "cpu/tests", "soc/rtl", "tools/gds_*.py", "tools/rvasm.py", "tools/rvgen.py", "src/widgets/handsoc_*.js"],
    "asic/signoff": ["cpu/common", "cpu/trap/*.sv", "asic/gds/*.py", "tools/gds.py"],
}
