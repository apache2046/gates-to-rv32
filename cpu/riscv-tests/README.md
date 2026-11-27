# riscv-tests（RV32UI 子集）

本目录是官方 [riscv-tests](https://github.com/riscv-software-src/riscv-tests) 中 RV32UI 指令测试的一份精简、自包含的拷贝，外加课程自写的最小运行环境，以及把每个测试转成 `$readmemh` 文件的构建脚本。

## 来源

- 上游仓库：`https://github.com/riscv-software-src/riscv-tests`
- 上游提交：`1b3f8bd665d79e5985753a558dae4e3718e2edc8`
- 原样拷贝（与上游逐字节相同）：`LICENSE`、`isa/macros/scalar/test_macros.h`、`isa/rv32ui/*.S`、`isa/rv64ui/*.S`（只含被 rv32ui 包装文件 `#include` 的那些）。
- 上游的 `env` 子模块（riscv-test-env）没有拷贝，由 `env/riscv_test.h` 取代。

## 改动

- 去掉了 `fence_i`（需要 Zifencei 和自修改代码）和 `ma_data`（需要非对齐访问陷阱和 CSR），课程 CPU 不支持。其余 rv32ui 测试全部保留（共 40 个，含 `ld_st`、`st_ld`）。
- `env/riscv_test.h`（新写）：不访问任何 CSR，没有陷阱。`_start` 在地址 0，先清零 x1..x31，测试以 `ebreak` 结束。
  - 通过：`gp == 1`、`a0 == 0`。
  - 失败：`gp == (失败用例号 << 1) | 1`，`a0` 与 `gp` 相同；`gp` 为 0 时失败码为 `0xFFFFFFFF`。
- `env/link.ld`（新写）：64 KiB 平坦 RAM 从 0 开始，`.text.init`、`.text`、`.rodata`、`.data`、`.bss` 依次排列。

## 重新构建

需要 `riscv64-elf-gcc`（含 rv32i/ilp32 multilib）、`objcopy`、`objdump` 和 Python 3：

```
python3 -B cpu/riscv-tests/build.py                # 构建全部测试，写 hex/<test>.hex 和 hex/<test>.dump
python3 -B cpu/riscv-tests/build.py add sub        # 只构建指定测试
python3 -B cpu/riscv-tests/build.py --check        # 重新构建并与已提交的 hex/ 比较，有差异退出码为 1
```

`hex/<test>.hex` 每行一个 8 位小写十六进制字（小端），从地址 0 开始，用 `$readmemh` 直接读入。构建时还会检查：镜像不超过 64 KiB、`_start` 在地址 0、反汇编里除 `ebreak` 外没有 CSR / `ecall` / `mret` / `unimp` / `fence`。
