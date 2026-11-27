// SoC 的测试台（Icarus Verilog）：时钟、复位，再加一个“串口终端”：它只看 uart_txd 这一根线，
// 像真的串口接收器那样把字符一位一位解出来打印。
//   +hex=文件     要运行的程序（装进 RAM）
//   +max=N        最多跑多少个周期（默认 2000000）
//   +trace=文件   每执行完一条指令记一行（和 cpu/tb/tb_cpu.sv 的格式相同，用来逐条对拍）
//   +vcd=文件     写波形
`timescale 1ns/1ps
module tb_soc;
    localparam int CLKS_PER_BIT = 4;                   // 仿真里把串口调得很快，省时间
    parameter  bit RAM_SYNC     = 1'b0;                // 编译时 -Ptb_soc.RAM_SYNC=1：RAM 在下降沿读写（第 16 章）

    logic       clk = 1'b0;
    logic       rst = 1'b1;
    logic       uart_txd, halt, retired;
    logic [7:0] gpio;
    rv_pkg::retire_t ret;

    soc #(.CLKS_PER_BIT(CLKS_PER_BIT), .RAM_SYNC(RAM_SYNC)) dut (.*);

    always #5 clk = ~clk;

    // ── 串口终端：等起始位，在每一位的正中间采样 ──
    logic [7:0] ch;
    always begin
        @(negedge uart_txd);
        repeat (CLKS_PER_BIT + CLKS_PER_BIT / 2) @(posedge clk);
        for (int i = 0; i < 8; i++) begin
            ch[i] = uart_txd;
            repeat (CLKS_PER_BIT) @(posedge clk);
        end
        $write("%c", ch);
    end

    // ── 运行 ──
    string trace_file, vcd_file;
    int    max_cycles = 2000000;
    int    cycles = 0, insns = 0, ftrace = 0;

    initial begin
        void'($value$plusargs("max=%d", max_cycles));
        if ($value$plusargs("trace=%s", trace_file)) ftrace = $fopen(trace_file, "w");
        if ($value$plusargs("vcd=%s", vcd_file)) begin
            $dumpfile(vcd_file);
            $dumpvars(0, tb_soc);
        end
        // 寄存器堆没有复位，仿真里它的初值是 x。C 程序一上来就会把“还没用过的寄存器”存到栈上，
        // 为了能和模拟器逐条对照，这里把它们清成 0（模拟器的初值）
        for (int i = 1; i < 32; i++) dut.u_core.u_regs.regs[i] = 32'd0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
    end

    always @(posedge clk) if (!rst) begin
        cycles++;
        if (retired) begin
            insns++;
            if (ftrace != 0) begin
                $fwrite(ftrace, "%08x %08x x%02d %08x %08x %x %08x", ret.pc, ret.insn, ret.rd, ret.rd_data,
                        (ret.mem_wmask != 0) ? ret.mem_addr : 32'd0, ret.mem_wmask, ret.mem_wdata);
                if (ret.trap) $fwrite(ftrace, " T");
                if (ret.intr) $fwrite(ftrace, " I");
                $fwrite(ftrace, "\n");
            end
        end
        if (halt) begin
            repeat (12 * CLKS_PER_BIT) @(posedge clk);          // 等串口把最后一个字符发完
            $display("停机：共 %0d 个周期，%0d 条指令", cycles, insns);
            if (ftrace != 0) $fclose(ftrace);
            $finish;
        end else if (cycles >= max_cycles) begin
            $display("\n超时：%0d 个周期后仍未停机，pc = 0x%08x", cycles, ret.pc);
            $fatal(1, "运行失败");
        end
    end
endmodule
