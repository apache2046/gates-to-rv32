# gates-to-rv32

从逻辑门讲到一颗能跑 C 程序的 RV32I 处理器，再把它放进 FPGA、综合到真实的开源工艺库：一套 SystemVerilog 实战教程，全程只用开源 EDA 工具。

教程是中文的，一共 22 章加 3 个附录。书里的每一段终端输出、每一张波形、原理图和图表，都不是手写的示意，而是生成网页时把随课代码实际运行一遍得到的：你在自己的电脑上敲同一条命令，会看到同样的结果。

## 怎么读

把仓库克隆下来，用浏览器打开根目录的 `index.html` 即可。页面是自包含的静态 HTML，不需要联网，也不需要装任何东西。

```sh
git clone https://github.com/apache2046/gates-to-rv32.git
cd gates-to-rv32
open index.html          # Linux 上用 xdg-open index.html
```

只读不动手也可以；想跟着做实验，见下面的“动手”。

## 目录

| 篇 | 章 | 做出来的东西 |
|---|---|---|
| 一　起步 | 0 数字逻辑基础 · 1 工具与第一个电路 · 2 位、向量与数 | 门、锁存器、触发器；二选一 |
| 二　组合逻辑 | 3 选择与译码 · 4 加减、比较与移位 | 七段译码器、32 位 ALU、乘法器 |
| 三　时序逻辑 | 5 时钟与触发器 · 6 状态机 · 7 存储器与握手 · 8 验证四式 | 计数器、串口、寄存器堆、FIFO；自检、随机、断言、形式验证；串口回显小系统 |
| 四　RV32I 处理器 | 9 指令集 · 10 单周期 CPU · 11 CPU 验证 · 12 – 13 五级流水 | 汇编器、指令集模拟器、单周期和五级流水处理器 |
| 五　从核到系统 | 14 例外与中断 · 15 SoC 与 C 程序 · 16 FPGA | 能响应中断、运行 C 程序的片上系统，布局布线与时序收敛 |
| 六　走向芯片 | 17 流片与工艺库 · 18 标准单元 · 19 静态时序分析 · 20 跨时钟域 · 21 签核 | 综合到 sky130 / ICsprout55，找出并改快关键路径，异步 FIFO |
| 附录 | A1 可综合子集速查 · A2 工具命令与支持矩阵 · A3 芯片设计术语 | |

每一章的结构相同：先讲概念，接着是一步一条命令的实验，章末有要点、自测题和带参考答案的练习。重要的设计都配有几份“只改错一行”的版本，用来看每种验证方法抓得住什么、漏掉什么。

## 动手

需要一台 macOS 或 Linux 电脑（Windows 请用 WSL）、Python 3、`make`，以及大约 2 GB 磁盘空间。不需要开发板。

```sh
python3 tools/setup.py      # 把 OSS CAD Suite 下载到 .tools/，不改动系统
make doctor                 # 逐个启动工具，打印版本
make labs                   # 把前面几章的实验全部跑一遍
```

后面的章节还要用到几样东西，各章里有说明：

| 从哪一章起 | 需要 | 怎么装 |
|---|---|---|
| 第 15 章 | RISC-V 的 GCC（`riscv64-elf-gcc`） | 系统的包管理器，见第 15 章 |
| 第 17 章 | sky130 标准单元库的一部分（约 40 MB） | `python3 tools/setup.py --pdk` |
| 第 18 章 | ICsprout55 工艺库的一部分（约 190 MB） | `python3 tools/setup.py --ics55` |
| 第 19 章 | OpenSTA（从源码编译） | `python3 tools/build_sta.py` |

全部内容是在 macOS（Apple Silicon）上构建和验证的。

## 仓库里有什么

| 目录 | 内容 |
|---|---|
| `index.html`、`book/` | 生成好的教程网页 |
| `labs/` | 第 0 – 9 章和第 20 章的实验：设计、测试台、故意写错的版本、练习和参考答案 |
| `cpu/` | 三颗处理器（单周期、五级流水、带陷入的流水）和整套验证环境 |
| `soc/` | 片上系统、启动代码、C 程序 |
| `fpga/` | 顶层、引脚约束，综合、布局布线和门级仿真的流程 |
| `asic/` | 看工艺库、综合到标准单元、静态时序分析的流程 |
| `tools/` | 随课工具：汇编器、指令集模拟器、随机指令生成器、对拍器等；`tools/book/` 是生成网页的脚本 |
| `src/` | 书稿（`src/*.txt`）、手绘图和网页里的小部件 |

每个目录的 `Makefile` 开头列出了全部目标。

## 重新生成网页

```sh
make book                               # 重建全书
python3 tools/book/build.py c05 a1      # 只重建指定的章
make check                              # 全课程回归：实验、练习、处理器、SoC、FPGA 和标准单元流程
```

书稿里只写“在这里运行哪条命令、输出里必须出现什么”，输出由构建脚本填进去；命令失败或者输出对不上，构建就报错。所以重建全书需要把上面那些工具都装齐，第一次要十几分钟，之后有缓存。

## 许可

- 代码（SystemVerilog 设计和测试台、程序、Makefile、Python / JavaScript 工具）：[MIT](LICENSE)。
- 教程的文字、图和生成的网页（`src/*.txt`、`index.html`、`book/`）：[CC BY 4.0](LICENSE-CC-BY-4.0)，转载和改编请署名并附上本仓库的地址。
- 第三方内容保留各自的许可证：
  - `cpu/riscv-tests/`：官方 [riscv-tests](https://github.com/riscv-software-src/riscv-tests) 的 RV32UI 子集，BSD 3-Clause，来源和改动见该目录的 `README.md`。
  - `asic/ks_wrong.v`：改自 [Yosys](https://github.com/YosysHQ/yosys) 的 Kogge-Stone 加法器映射文件，ISC，声明在文件开头。

工艺库不在仓库里，由 `tools/setup.py` 从各自的上游下载。其中 ICsprout55 目前是预览版，上游明确禁止用于量产流片。

## 致谢

这套教程建立在这些开源项目之上：Yosys、SymbiYosys、nextpnr、Icarus Verilog、Verilator、GTKWave（经由 YosysHQ 的 OSS CAD Suite）、netlistsvg、OpenSTA、RISC-V GNU 工具链、riscv-tests，以及 SkyWater sky130 和 ICsprout55 两个开源 PDK。
