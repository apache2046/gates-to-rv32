// 处理器的测试台（Icarus）：时钟、复位、什么时候结束，再把执行过程记到文件里。
// 处理器、存储器和设备都在 machine.sv 里；程序用 +hex=文件 指定（machine 的其他参数也照样能用）。
//   +max=N        最多跑多少个周期（默认 200000）
//   +trace=文件   每执行完一条指令记一行，格式和 rvsim --lines 相同，用来逐条对照
//   +regs=文件    停机时把 32 个寄存器写到文件
//   +vcd=文件     写波形
// 编译时 -DMONITOR=模块名：再装一个只看不动的监视模块。它的端口只有 clk 和 rst，
// 用层次名 tb_cpu.sys.dut.… 去看内部信号。
`timescale 1ns/1ps
module tb_cpu;
    logic            clk = 1'b0;
    logic            rst = 1'b1;
    logic            halt, illegal, finished;
    logic [31:0]     exit_code;
    rv_pkg::retire_t ret;

    machine sys (.*);

`ifdef MONITOR
    `MONITOR mon (.clk, .rst);
`endif

    always #5 clk = ~clk;

    int    cycles = 0, insns = 0, max_cycles = 200000;
    int    ftrace = 0, fregs;
    string trace_file, regs_file, vcd_file;

    initial begin
        void'($value$plusargs("max=%d", max_cycles));
        if ($value$plusargs("trace=%s", trace_file)) ftrace = $fopen(trace_file, "w");
        if ($value$plusargs("vcd=%s", vcd_file)) begin
            $dumpfile(vcd_file);
            $dumpvars(0, tb_cpu);
        end
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
    end

    // 每个时钟沿看一眼退休口：这个周期有没有指令执行完，要不要结束
    always @(posedge clk) if (!rst) begin
        cycles++;
        if (ret.valid) begin
            insns++;
            if (ftrace != 0) begin
                $fwrite(ftrace, "%08x %08x x%02d %08x %08x %x %08x",
                        ret.pc, ret.insn, ret.rd, ret.rd_data,
                        (ret.mem_wmask != 0) ? ret.mem_addr : 32'd0, ret.mem_wmask, ret.mem_wdata);
                if (ret.trap) $fwrite(ftrace, " T%0x", ret.cause);            // 引发了异常：编号
                if (ret.intr) begin                                           // 中断 handler 的第一条
                    if (ret.trap) $fwrite(ftrace, " I");
                    else          $fwrite(ftrace, " I%0x", ret.cause[30:0]);
                end
                $fwrite(ftrace, "\n");
            end
        end
        if (illegal) begin
            $display("非法指令：pc = 0x%08x，机器码 %08x", ret.pc, ret.insn);
            finish_run(1);
        end else if (halt) begin
            $display("停机：ebreak，pc = 0x%08x，共 %0d 个周期，%0d 条指令，CPI = %0.2f",
                     ret.pc, cycles, insns, real'(cycles) / insns);
            finish_run(0);
        end else if (finished) begin
            $display("停机：程序写了关机口，代码 %0d，共 %0d 个周期，%0d 条指令，CPI = %0.2f",
                     exit_code, cycles, insns, real'(cycles) / insns);
            finish_run(exit_code != 0);
        end else if (cycles >= max_cycles) begin
            $display("超时：%0d 个周期后仍未停机，pc = 0x%08x", cycles, ret.pc);
            finish_run(1);
        end
    end

    task automatic finish_run(input logic bad);
        if (ftrace != 0) $fclose(ftrace);
        if ($value$plusargs("regs=%s", regs_file)) begin
            fregs = $fopen(regs_file, "w");
            $fdisplay(fregs, "%08x", 32'd0);                                   // x0
            for (int i = 1; i < 32; i++) $fdisplay(fregs, "%08x", sys.dut.u_regs.regs[i]);
            $fclose(fregs);
        end
        if (bad) $fatal(1, "运行失败");
        $finish(0);
    endtask
endmodule
