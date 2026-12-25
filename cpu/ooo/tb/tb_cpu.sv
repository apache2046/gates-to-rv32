// 双退休口处理器的测试台（Icarus）：时钟、复位、什么时候结束，再把执行过程记到文件里。用法和 cpu/tb/tb_cpu.sv 相同。
//   +max=N   +trace=文件   +regs=文件   +vcd=文件       编译时 -DMONITOR=模块名 再装一个监视模块（见 pipelog.sv）
`timescale 1ns/1ps
module tb_cpu;
    logic            clk = 1'b0;
    logic            rst = 1'b1;
    logic            halt, illegal, finish0, finish1;
    logic [31:0]     exit_code;
    rv_pkg::retire_t ret0, ret1;
    perf_t perf;

    machine sys (.*);

`ifdef MONITOR
    `MONITOR mon (.clk, .rst);                // 只看不动的监视模块，用层次名 tb_cpu.sys.dut.… 去看内部信号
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

    // 一条退休记录写一行，格式和 rvsim --lines 相同
    task automatic record(input rv_pkg::retire_t r);
        insns++;
        if (ftrace != 0) begin
            $fwrite(ftrace, "%08x %08x x%02d %08x %08x %x %08x", r.pc, r.insn, r.rd, r.rd_data,
                    (r.mem_wmask != 0) ? r.mem_addr : 32'd0, r.mem_wmask, r.mem_wdata);
            if (r.trap) $fwrite(ftrace, " T%0x", r.cause);
            if (r.intr) begin
                if (r.trap) $fwrite(ftrace, " I");
                else        $fwrite(ftrace, " I%0x", r.cause[30:0]);
            end
            $fwrite(ftrace, "\n");
        end
    endtask

    // 每个周期先看 ret0，再看 ret1：这就是程序的次序。第一条已经让程序结束的话，第二条不算
    always @(posedge clk) if (!rst) begin
        cycles++;
        if (ret0.valid)             record(ret0);
        if (ret1.valid && !finish0) record(ret1);
        if (illegal) begin
            $display("非法指令：pc = 0x%08x", ret0.pc);
            finish_run(1);
        end else if (halt) begin
            $display("停机：ebreak，pc = 0x%08x，共 %0d 个周期，%0d 条指令，IPC = %0.2f", ret0.pc, cycles, insns, real'(insns) / cycles);
            finish_run(0);
        end else if (finish0 || finish1) begin
            $display("停机：程序写了关机口，代码 %0d，共 %0d 个周期，%0d 条指令，IPC = %0.2f", exit_code, cycles, insns, real'(insns) / cycles);
            finish_run(exit_code != 0);
        end else if (cycles >= max_cycles) begin
            $display("超时：%0d 个周期后仍未停机，pc = 0x%08x", cycles, ret0.pc);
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
        $finish;
    endtask
endmodule
