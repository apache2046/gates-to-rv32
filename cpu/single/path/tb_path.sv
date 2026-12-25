// 试出“哪几根线在起作用”。让处理器跑一个程序，每个周期停下来做一轮试验：
// 把一根线上的值强行换成别的数，看这条指令的结果（下一个 PC、写寄存器、读写存储器）变不变。
// 换了 64 个数都不变，就说明这条指令用不到它。这张表不是从代码里推出来的，是一根一根试出来的。
`timescale 1ns/1ps
module tb_path;
    logic            clk = 1'b0, rst = 1'b1, halt, illegal, finished;
    logic [31:0]     exit_code, junk;
    rv_pkg::retire_t ret;
    machine sys (.*);

    // 一条指令的全部结果：和它有关的才算数，比如不写寄存器的时候，写回的数据是什么都行
    logic [170:0] outcome, base;
    logic         wr, ld, st;
    assign wr = sys.dut.reg_we && (sys.dut.rd != 5'd0);
    assign ld = sys.dmem_re;
    assign st = (sys.dmem_wstrb != 4'd0);
    always_comb outcome = {sys.dut.pc_next, wr, wr ? {sys.dut.rd, sys.dut.wb_data} : 37'd0,
                           ld, sys.dmem_wstrb, (ld || st) ? sys.dut.alu_y : 32'd0,
                           {32{st}} & sys.dmem_wdata & {{8{sys.dmem_wstrb[3]}}, {8{sys.dmem_wstrb[2]}},
                                                        {8{sys.dmem_wstrb[1]}}, {8{sys.dmem_wstrb[0]}}}, 32'd0};
    // 先试 0、全 1、最小和最大的有符号数，再试随机数。只试随机数会漏：100 几乎小于每一个随机的无符号数，
    // 换来换去，bltu 的结果都不变
    function automatic logic [31:0] pick(input int k);
        case (k)
            0:       pick = 32'h0000_0000;
            1:       pick = 32'hFFFF_FFFF;
            2:       pick = 32'h8000_0000;
            3:       pick = 32'h7FFF_FFFF;
            default: pick = $urandom;
        endcase
    endfunction

    logic         used;
    logic [31:0]  was;
`define TRY(NET) \
        was = sys.dut.NET; used = 1'b0; force sys.dut.NET = junk; \
        for (int k = 0; k < 64; k++) begin junk = pick(k); #1; if (outcome !== base) used = 1'b1; end \
        release sys.dut.NET; #1; $write(" %s=%h:%0d", `"NET`", was, used); \
        if (outcome !== base) $fatal(1, "松开 %s 之后没有恢复原样", `"NET`");

    initial begin
        repeat (2) begin #5 clk = 1'b1; #5 clk = 1'b0; end
        rst = 1'b0;
        #1;
        for (int n = 0; n < 200 && !halt; n++) begin
            base = outcome;
            $write("P pc=%h insn=%h next=%h rd=%0d a_sel=%0d b_sel=%0d alu_op=%0d wb_sel=%0d reg_we=%0d mem_re=%0d mem_we=%0d branch=%0d jump=%0d jalr=%0d take=%0d",
                   sys.dut.pc, sys.dut.insn, sys.dut.pc_next, wr ? sys.dut.rd : 5'd0, sys.dut.ctrl.a_sel, sys.dut.ctrl.b_sel, sys.dut.ctrl.alu_op,
                   sys.dut.ctrl.wb_sel, sys.dut.ctrl.reg_we, sys.dut.ctrl.mem_re, sys.dut.ctrl.mem_we, sys.dut.ctrl.branch,
                   sys.dut.ctrl.jump, sys.dut.ctrl.jalr, sys.dut.take);
            $write(" wstrb=%b wdata=%h rdata=%h", sys.dmem_wstrb, sys.dmem_wdata, sys.dmem_rdata);
            `TRY(imm)
            `TRY(rs1_data)
            `TRY(rs2_data)
            `TRY(alu_a)
            `TRY(alu_b)
            `TRY(alu_y)
            `TRY(load_data)
            `TRY(wb_data)
            `TRY(pc_plus4)
            $write("\n");
            clk = 1'b1;
            #5 clk = 1'b0;
            #5;
        end
        $display("P pc=%h insn=%h halt", sys.dut.pc, sys.dut.insn);
        $finish(0);
    end
endmodule
