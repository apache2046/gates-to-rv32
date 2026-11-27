// 处理器的测试台：一片存储器、时钟与复位，再把执行过程记到文件里。
//   +hex=文件     要运行的程序（$readmemh 格式），装到地址 0
//   +max=N        最多跑多少个周期（默认 200000）
//   +trace=文件   每执行完一条指令记一行（格式与 rvsim --lines 相同，用来逐条对照）
//   +regs=文件    停机时把 32 个寄存器写到文件
//   +vcd=文件     写波形
//   +irq=N        每隔 N 拍额外请求一次定时器中断，直到处理器响应（第 14 章的随机测试用）
// 被测的处理器由宏 CORE 指定（编译时 -DCORE=rv32_pipe），默认是单周期的 rv32_single。
`timescale 1ns/1ps
`ifndef CORE
`define CORE rv32_single
`endif
module tb_cpu;
    localparam int MEM_WORDS = 16384;                  // 64 KiB

    logic        clk = 1'b0;
    logic        rst = 1'b1;
    logic [31:0] imem_addr, imem_rdata;
    logic [31:0] dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]  dmem_wstrb;
    logic        dmem_re;
    logic        halt, illegal;
    logic        irq_timer;                            // 只有带陷入的核（第 14 章）才有这个端口
    rv_pkg::retire_t ret;

    `CORE dut (.*);

    always #5 clk = ~clk;

    // ── 存储器：一个数组，两个读口（取指、访存），一个按字节写的写口 ──
    logic [31:0] mem [MEM_WORDS];
    logic        in_ram, in_timer;
    logic [31:0] timer_rdata;
    int          cycles = 0, insns = 0;

    assign in_ram     = (dmem_addr[31:16] == 16'h0000);
    assign imem_rdata = mem[imem_addr[15:2]];
    assign dmem_rdata = in_ram ? mem[dmem_addr[15:2]] : (dmem_addr == 32'h1000_0004) ? 32'd1 : in_timer ? timer_rdata : 32'd0;

    // ── 定时器（第 14 章）：mtime 每拍加 1；mtime >= mtimecmp 时请求中断。没有 irq_timer 端口的处理器不受影响 ──
    //    0x2000_0000 mtime 低 32 位，+4 高 32 位，+8 mtimecmp 低 32 位，+12 高 32 位
    logic [63:0] mtime = 64'd0, mtimecmp = '1;
    logic        irq_inject = 1'b0;
    int          irq_every = 0;

    assign in_timer    = (dmem_addr[31:4] == 28'h2000_000);
    assign timer_rdata = dmem_addr[3] ? (dmem_addr[2] ? mtimecmp[63:32] : mtimecmp[31:0]) : (dmem_addr[2] ? mtime[63:32] : mtime[31:0]);
    assign irq_timer   = (mtime >= mtimecmp) || irq_inject;

    always @(posedge clk) begin
        if (!rst) mtime <= mtime + 64'd1;
        if (in_timer && dmem_wstrb == 4'b1111) begin
            case (dmem_addr[3:2])
                2'd0: mtime[31:0]     <= dmem_wdata;
                2'd1: mtime[63:32]    <= dmem_wdata;
                2'd2: mtimecmp[31:0]  <= dmem_wdata;
                2'd3: mtimecmp[63:32] <= dmem_wdata;
            endcase
        end
        if (irq_every != 0 && !rst && (cycles % irq_every) == irq_every - 1) irq_inject <= 1'b1;
        if (ret.valid && ret.intr) irq_inject <= 1'b0;
    end

    always @(posedge clk) begin
        if (in_ram) begin
            for (int i = 0; i < 4; i++)
                if (dmem_wstrb[i]) mem[dmem_addr[15:2]][8*i +: 8] <= dmem_wdata[8*i +: 8];
        end else if (dmem_addr == 32'h1000_0000 && dmem_wstrb[0]) begin
            $write("%c", dmem_wdata[7:0]);             // 串口：把写进来的字节当作字符打印
        end
    end

    // ── 运行 ──
    string hex_file, trace_file, regs_file, vcd_file;
    int    max_cycles = 200000;
    int    ftrace = 0, fregs, fhex, nwords = 0;
    logic [31:0] word;

    initial begin
        if (!$value$plusargs("hex=%s", hex_file)) $fatal(1, "用 +hex=文件 指定要运行的程序");
        void'($value$plusargs("max=%d", max_cycles));
        void'($value$plusargs("irq=%d", irq_every));
        for (int i = 0; i < MEM_WORDS; i++) mem[i] = 32'd0;
        fhex = $fopen(hex_file, "r");
        if (fhex == 0) $fatal(1, "打不开 %s", hex_file);
        while ($fscanf(fhex, "%h", word) == 1) mem[nwords++] = word;       // 每行一个 32 位字，从地址 0 往上放
        $fclose(fhex);
        if ($value$plusargs("trace=%s", trace_file)) ftrace = $fopen(trace_file, "w");
        if ($value$plusargs("vcd=%s", vcd_file)) begin
            $dumpfile(vcd_file);
            $dumpvars(0, tb_cpu);
        end
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
    end

    always @(posedge clk) if (!rst) begin
        cycles++;
        if (ret.valid) begin
            insns++;
            if (ftrace != 0) begin
                $fwrite(ftrace, "%08x %08x x%02d %08x %08x %x %08x", ret.pc, ret.insn, ret.rd, ret.rd_data,
                        (ret.mem_wmask != 0) ? ret.mem_addr : 32'd0, ret.mem_wmask, ret.mem_wdata);
                if (ret.trap) $fwrite(ftrace, " T");           // 这条指令引发了例外（第 14 章）
                if (ret.intr) $fwrite(ftrace, " I");           // 这条指令是中断处理程序的第一条
                $fwrite(ftrace, "\n");
            end
        end
        if (illegal) begin
            $display("非法指令：pc = 0x%08x，机器码 %08x", ret.pc, ret.insn);
            finish_run(1);
        end else if (halt) begin
            $display("停机：ebreak，pc = 0x%08x，共 %0d 个周期，%0d 条指令", ret.pc, cycles, insns);
            finish_run(0);
        end else if (cycles >= max_cycles) begin
            $display("超时：%0d 个周期后仍未停机，pc = 0x%08x", cycles, ret.pc);
            finish_run(1);
        end
    end

`ifdef PIPEVIEW
    // ── 流水线观察口（只对 rv32_pipe；make pipe-名字 时才编译进来）：每拍记下五级里各是哪条指令 ──
    //   +pipe=文件   每拍一行：拍号，然后 IF / ID / EX / MEM / WB 各一对“pc 有效位”，再是停顿、冲刷、改向和四个转发标志，
    //                最后两位只有带陷入的核才有：三段全作废、响应中断
    string pipe_file;
    int    fpipe = 0, beat = 0;
    initial if ($value$plusargs("pipe=%s", pipe_file)) fpipe = $fopen(pipe_file, "w");
    always @(posedge clk) if (!rst && fpipe != 0) begin
        beat = beat + 1;
        $fdisplay(fpipe, "%0d %08x %b %08x %b %08x %b %08x %b %08x %b %b %b %b %b%b%b%b %b%b", beat,
                  dut.pc, !dut.stopped, dut.if_id.pc, dut.if_id.valid, dut.id_ex.pc, dut.id_ex.valid,
                  dut.ex_mem.ret.pc, dut.ex_mem.valid, dut.mem_wb.ret.pc, dut.mem_wb.valid,
                  dut.stall, dut.kill, dut.redirect,
                  dut.id_ex.valid && dut.id_ex.uses_rs1 && dut.fwd1_mem, dut.id_ex.valid && dut.id_ex.uses_rs1 && !dut.fwd1_mem && dut.fwd1_wb,
                  dut.id_ex.valid && dut.id_ex.uses_rs2 && dut.fwd2_mem, dut.id_ex.valid && dut.id_ex.uses_rs2 && !dut.fwd2_mem && dut.fwd2_wb,
`ifdef PIPE_TRAPS
                  dut.flush_all, dut.take_irq
`else
                  1'b0, 1'b0
`endif
                  );
    end
`endif

    task automatic finish_run(input int code);
        if (ftrace != 0) $fclose(ftrace);
        if ($value$plusargs("regs=%s", regs_file)) begin
            fregs = $fopen(regs_file, "w");
            $fdisplay(fregs, "%08x", 32'd0);                                   // x0
            for (int i = 1; i < 32; i++) $fdisplay(fregs, "%08x", dut.u_regs.regs[i]);
            $fclose(fregs);
        end
        if (code != 0) $fatal(1, "运行失败");
        $finish;
    endtask
endmodule
