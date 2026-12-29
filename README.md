# SystemVerilog × RV32 自学教程

从一个逻辑门，到自己的处理器启动 Linux、变成芯片，装进一台自己的小电脑。

一套写给自学者的硬件设计教程，中文，82 章、7 个项目、9 个附录，一共 671 个实验、1331 张图、511 道练习。全程只用开源工具，在一台普通电脑上就能做完，不需要开发板。

书里的每一段终端输出、每一张波形、原理图、图表和版图，都是生成网页时把随课代码实际运行一遍得到的：在自己的电脑上敲同一条命令，会看到同样的结果。

| <img src="src/home/zoom-atom.webp" width="190" alt="硅原子"><br>硅原子 | <img src="src/home/zoom-fet.webp" width="190" alt="一只晶体管"><br>一只晶体管 | <img src="src/home/zoom-inv.webp" width="190" alt="一个反相器"><br>一个反相器 | <img src="src/home/zoom-count.webp" width="190" alt="一个八位计数器"><br>一个八位计数器 |
|:--:|:--:|:--:|:--:|
| <img src="src/home/zoom-die.webp" width="190" alt="整颗芯片"><br>整颗芯片 | <img src="src/home/zoom-pack.webp" width="190" alt="装进封装"><br>装进封装 | <img src="src/home/zoom-board.webp" width="190" alt="焊上电路板"><br>焊上电路板 | <img src="src/home/zoom-desk.webp" width="190" alt="一台小电脑"><br>一台小电脑 |

## 怎么开始

在线阅读：<https://apache2046.github.io/gates-to-rv32/>

也可以把仓库克隆下来，用浏览器打开 `index.html`。网页是静态的，不需要联网，也不需要装任何东西：

```sh
git clone https://github.com/apache2046/gates-to-rv32.git
cd gates-to-rv32
open index.html             # Linux 上用 xdg-open index.html
```

跟着做实验，先装工具。工具装在课程目录的 `.tools/` 里，不改动系统；删掉这个文件夹就等于全部卸载：

```sh
python3 tools/setup.py      # macOS 约 500 MB，Linux 约 700 MB
python3 tools/doctor.py     # 逐个启动，确认能用
```

需要一台 macOS 或 Linux 电脑（Windows 请用 WSL）、Python 3.9 以上、`make` 和一个 C++ 编译器，大约 3 GB 磁盘。文件夹的完整路径里不要有空格。

然后打开第 1 章，或者先看[学习指南](book/guide.html)：里面有一份自测，告诉你该从哪里读起，还能按每周的时间排出计划。

## 内容

| 篇 | 章 |
|---|---|
| 一　起步 | 1 装好工具，第一个电路 · 2 从晶体管到逻辑门 · 3 锁存器与触发器 · 4 位、向量与数 |
| 二　组合逻辑 | 5 选择与译码 · 6 加法器一家 · 7 比较、移位与 ALU · 8 乘、除与小数 · **项目：七段显示计算器** |
| 三　时序逻辑 | 9 时钟、寄存器与 <= · 10 时钟能跑多快 · 11 状态机 · 12 状态机加数据通路 · 13 出了错怎么追 · 14 存储器与寄存器堆 · 15 四条指令的处理器 · 16 握手、FIFO 与仲裁 · 17 把设计写大 · **项目：串口计算器** |
| 四　验证 | 18 仿真器是怎么工作的 · 19 自检、随机与覆盖率 · 20 断言 · 21 形式验证 · 22 面向对象的测试台 · 23 UVM · 24 用 Python 写测试台 · **项目：抓虫大赛** |
| 五　RV32I 处理器 | 25 RV32I 指令集 · 26 指令集模拟器与工具链 · 27 单周期处理器 · 28 多周期处理器 · 29 把处理器测到放心 · 30 五级流水（上） · 31 五级流水（下） · 32 异常、中断与特权级 · **项目：给处理器加指令** |
| 六　让处理器更快 | 33 乘除法与多周期部件 · 34 压缩指令 · 35 分支预测 · 36 cache（上） · 37 cache（下） · 38 双发射 · 39 乱序执行 · 40 性能分析 |
| 七　从核到系统 | 41 总线与互连 · 42 SoC 与 C 程序 · 43 外设、DMA 与中断控制器 · 44 写一个小内核 · 45 用 GDB 调试处理器 · 46 自定义指令与矩阵加速器 · 47 启动 Linux · **项目：做一台游戏机** |
| 八　FPGA | 48 FPGA 里有什么 · 49 布局布线与时序收敛 · 50 上板与板上调试 |
| 九　半导体与工艺 | 51 芯片的一生与工艺库 · 52 半导体与晶体管 · 53 晶圆厂里的几百步 · 54 晶体管级仿真 · 55 基准、稳压、复位与锁相环 · 56 先进工艺 |
| 十　从 RTL 到整颗芯片 | 57 工艺库里有什么 · 58 标准单元库 · 59 综合到标准单元 · 60 静态时序分析 · 61 跨时钟域与复位 · 62 功耗 · 63 可测性设计 · 64 从网表到版图 · 65 供电、串扰与电迁移 · 66 签核与开源流片 · 67 整颗芯片：焊盘与封口 · **项目：一颗自己的小芯片** |
| 十一　封装、电路板与整机 | 68 封装（上） · 69 封装（下）：2.5D 与 3D · 70 电路板是怎样做出来的 · 71 画原理图 · 72 布局与布线 · 73 信号与电源完整性 · 74 打样、焊接与上电 · **项目：一台自己的小电脑** |
| 十二　手工打磨 | 75 手工搭门 · 76 工具想不到的结构 · 77 自己画一个单元 · 78 手工布局布线 · 79 整颗处理器再做一遍 · 80 让 LLM 当优化工程师 |
| 十三　再往前 | 81 读懂开源处理器 · 82 毕业设计 |
| 附录与速查 | 可综合写法速查 · 验证写法速查 · 工具命令与支持矩阵 · RV32 指令卡 · 排错手册 · 术语表 · 公式与数量级 · 自测 152 题 · 资料与标准 |
| 学习工具 | 学习指南 · 复习卡片 · RV32 实验台 |

每一章的结构都一样：先讲概念，接着是一步一条命令的实验；关键的地方请你先猜，再看答案；重要的设计都配有几份故意写错的版本，用来看每种检查抓得住什么、漏掉什么；章末有要点、常见错误、自测题、带分层提示的练习和复习卡片。

2026 年 11 月的第一版（22 章加 3 个附录）在 [`v1` 分支](https://github.com/apache2046/gates-to-rv32/tree/v1)。

## 学到后面再装的

| 从哪里起 | 命令 | 大小 |
|---|---|---|
| UVM | `python3 tools/setup.py --uvm` | 约 5 MB |
| 用 Python 写测试台 | `python3 tools/setup.py --cocotb` | 约 0.1 MB |
| 指令集模拟器与工具链 | `python3 tools/setup.py --riscv` | 约 400 MB |
| 写一个小内核 | `python3 tools/setup.py --freertos` | 约 1.2 MB |
| 启动 Linux | `python3 tools/setup.py --linux` | 约 1.4 MB |
| 芯片的一生与工艺库 | `python3 tools/setup.py --pdk` | 约 40 MB |
| 用 SPICE 看标准单元 | `python3 tools/setup.py --spice` | 约 15 MB |
| 更小的晶体管 | `python3 tools/setup.py --asap7` | 约 10 MB |
| 综合到标准单元 | `python3 tools/setup.py --ics55 --ihp` | 约 200 MB |
| 静态时序分析 | `python3 tools/setup.py --sta` | 从源码编译 |
| 从网表到版图 | `python3 tools/setup.py --gds` | 约 310 MB |
| 整颗芯片 | `python3 tools/setup.py --chip` | 约 580 MB |
| 读懂开源处理器 | `python3 tools/setup.py --cores` | 约 16 MB |

`python3 tools/setup.py --all` 一次装齐。画原理图和电路板要用 [KiCad](https://www.kicad.org/download/) 10，它是普通的桌面程序，要自己安装；没有装也不耽误看书，这几章的结果都已经放在仓库里。

## 做练习

```sh
cd labs/toolbox
make grade-maj3             # 批改练习 maj3，通过后网页上会打勾
make reset-maj3             # 恢复最初的骨架，你写的内容另存一份
python3 tools/grade.py      # 在课程的根目录里运行：看全书的进度
```

## 文件夹

| 目录 | 内容 |
|---|---|
| `index.html`、`book/` | 生成好的网页 |
| `labs/` | 第一到第四篇的实验，一章一个目录：设计、测试台、写错的版本、练习、参考答案 |
| `cpu/` | 从单周期到乱序的每一颗处理器，公用的验证环境和官方测试 |
| `iss/` | 快速的指令集模拟器，也是逐条对照用的标准答案 |
| `soc/` | 总线、外设、C 程序、小内核、调试模块、加速器、Linux |
| `fpga/` | FPGA 的综合、布局布线、时序收敛和下载文件 |
| `asic/` | 半导体器件和工艺的模拟器、SPICE、工艺库、综合、时序、功耗、可测性、版图、整颗芯片、封装；`asic/hand/` 是第十二篇的手工网表、单元和版图 |
| `pcb/` | 电路板：从 Gerber 到工厂、原理图、布局布线、信号完整性、上电；`pcb/g1` 是那台小电脑的板子（KiCad 工程和生产文件） |
| `computer/` | 那台小电脑的 RTL、固件、整机仿真和 FPGA 工程 |
| `tools/` | 随课工具：安装、自检、批改练习、汇编器、模拟器……；`tools/book/` 是生成网页的脚本 |
| `src/` | 书稿、图、交互部件、三维场景；`src/book.py` 是全书的登记表，`src/WRITING.txt` 讲书稿的写法和标记 |

每个目录的 `Makefile` 开头列出了全部目标；`make` 会把真正执行的命令打印出来。

## 全部重跑一遍

```sh
make check                              # 全书回归；QUICK=1 跳过耗时的几项
make book                               # 重新生成全部网页
python3 tools/book/build.py fsm mem     # 只重新生成指定的章
```

书稿里只写“在这里运行哪条命令、输出里必须出现什么”，输出由构建脚本填进去。命令失败，或者输出对不上，构建就报错。重新生成全书需要把上面的工具都装齐，第一次要几个小时，之后有缓存。

## 验证过什么，没有验证过什么

- 全部实验、练习的参考答案和网页里引用的命令，都在一台 Apple 芯片的 Mac 上，用 `tools/setup.py` 装的那些版本实际运行过；`make check` 只用系统自带的 `PATH` 也跑过一遍。第十二篇的版图要布几十分钟到几个小时，网页里引用的是录下来的结果，其中一部分是在一台 x86-64 的 Linux 上布的；`make recipe` 在 Mac 上从头跑通过。
- Linux：在一台 Ubuntu 22.04（x86-64）上用安装脚本装过版图工具，第十二篇的综合、布局布线和签核在上面跑过；全书的实验没有在 Linux 上整个跑过一遍。ARM64 和 WSL 没有试过。每个安装脚本都给它们准备了对应的下载地址，地址都确认过存在。碰到问题先看附录[排错手册](book/a5-trouble.html)。
- FPGA：时序由工具查过；iCESugar 和小电脑的位流都读回成电路再仿真过，ULX3S 的整个系统用综合出来的网表仿真过。都没有下载到真的板子上。
- 芯片：sky130 的版图过了 Magic 的设计规则检查和 Netgen 的 LVS，又照 KLayout 的规则文件查过一遍，只有别人画好的 SRAM 宏里面报错；SG13G2 的整颗芯片也照 IHP 公开的规则文件查过。这些规则都是翻成 Python 来跑的，不是 KLayout 程序本体。第十二篇带存储器的三颗新芯片没有布完线，书里写的是估计值。都没有真的流片。
- 电路板：KiCad 的 ERC 和 DRC 都是 0；从它的网表生成了整块板的仿真，焊 FPGA、焊自己的芯片，两种都从插上电走到自检通过。没有送去做，也没有焊过。
- 半导体、工艺、封装、信号、焊接这些章里的数，来自公开的手册和论文，或者由随课的程序算出来，再和 ngspice 或者公布的结果对过。每一章都写明了这些数能信到哪里。
- 书里的运行时间是在同一台机器上量的，换一台会不同；周期数这类仿真出来的数，用同样的版本会得到同样的结果；单元数、面积、频率这些综合和布局布线出来的数，在同一种系统上也一样，换一种系统会有出入，同一个版本在 macOS 和 Linux 上，见过最多差一成多。

## 许可

- 代码（SystemVerilog 设计和测试台、程序、Makefile、Python 和 JavaScript 工具）：[MIT](LICENSE)。
- 文字、图和生成的网页（`src/ch/`、`src/figs/`、`index.html`、`book/`）：[CC BY 4.0](LICENSE-CC-BY-4.0)。
- 下面这些第三方内容保留各自的许可证，原文和来源在各目录的 `LICENSE` 和 `SOURCE.txt` 里。

| 位置 | 内容 | 许可证 |
|---|---|---|
| `cpu/tests/`、`cpu/zbb/tests/` | RISC-V 官方测试 riscv-tests 和它的环境 | BSD 三条款 |
| `cpu/bench/dhrystone/` | Dhrystone，来自 riscv-tests | BSD 三条款 |
| `cpu/bench/coremark/` | CoreMark；“CoreMark” 是 EEMBC 的注册商标 | Apache-2.0，外加商标使用条件 |
| `asic/gds/designs/tt/`、`asic/tiny/*/` | 按 Tiny Tapeout 的项目模板搭的骨架 | Apache-2.0 |
| `asic/gds/designs/soc/` | 一块 SRAM 宏的外形，来自 OpenRAM 生成的 sky130_sram_macros | Apache-2.0 |
| `asic/sta/bugs/ks_wrong.v` | 由 Yosys 自带的 Kogge-Stone 加法器改来 | ISC |
| `src/gens/rv32ref_opcodes/` | 指令编码表，来自 riscv-opcodes | BSD 三条款 |
| `soc/accel/data/` | 手写数字，来自 UCI 的 Optical Recognition of Handwritten Digits | CC BY 4.0 |
| `asic/device/data/`、`asic/package/data/io30.csv` | SG13G2 晶体管的实测曲线和一张引脚延迟表，来自 IHP 的开源工艺库 | Apache-2.0 |
| `asic/node/data/`、`src/scenes/data/` | ASAP7 的版图和晶体管曲线；sky130 单元的版图 | BSD 三条款；Apache-2.0 |
| `asic/pdk/data/`、`asic/cellib/data/` | sky130 的规则表、单元和硅片实测数据，来自 SkyWater 的开源工艺库；一张估算连线用的小表来自 OpenROAD-flow-scripts | Apache-2.0；小表见那里的 `SOURCE.txt` |
| `asic/hand/structure/data/slp/` | AES S 盒的门级电路，来自 NIST 的 Circuits 目录 | NIST 的作品，在美国不受版权保护；说明见那里的 `SOURCE.txt` |
| `pcb/*/out/` 里的 KiCad 工程 | 内嵌的一部分符号和焊盘图形来自 KiCad 的官方库 | CC BY-SA 4.0，用在自己的设计里有例外条款 |

工艺库、编译器和其他工具不在这个文件夹里，由 `tools/setup.py` 从各自的上游下载。其中 ICsprout55 是预览版，上游明确禁止用于量产流片。

## 致谢

这套教程建立在许多开源项目之上：Yosys、SymbiYosys、nextpnr、Project IceStorm、Project Trellis、Icarus Verilog、Verilator、GTKWave、Surfer、cocotb、OpenOCD（大多经由 YosysHQ 的 OSS CAD Suite），netlistsvg、UVM、RISC-V GNU 工具链、riscv-tests、Sail 的 RISC-V 模型、riscv-formal、CoreMark、FreeRTOS、Linux、BusyBox、OpenSTA、OpenROAD、LibreLane、Magic、Netgen、KLayout、ngspice、OpenVAF、Tiny Tapeout，KiCad，画三维图用的 Blender，SkyWater sky130、ICsprout55、IHP SG13G2 三个开源工艺库和预测工艺 ASAP7，以及书里读过、比过的 PicoRV32、SERV、Hazard3、Ibex、VexRiscv 等处理器。
