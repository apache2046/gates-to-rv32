// 每个周期停下来看一眼：现在是哪个状态，各根线上是什么数，这个沿上谁会更新；
// 再把几根线上的值逐个换掉，试出这个周期里哪几根在起作用（做法和 ../single/path/tb_path.sv 相同）。
`timescale 1ns/1ps
module tb_path;
    logic            clk = 1'b0, rst = 1'b1, halt, illegal, finished;
    logic [31:0]     exit_code, junk;
    rv_pkg::retire_t ret;
    machine sys (.*);

    // 这个沿上会发生的全部事情，和当前指令有关的才算数
    logic         w_pc, w_ir, w_a, w_take, w_rd, w_mem;
    logic [2:0]   st;
    logic [309:0] outcome, base;
    assign st     = 3'(sys.dut.state);
    assign w_pc   = sys.dut.pc_we;
    assign w_ir   = sys.dut.fetched;
    assign w_a    = (st == 3'd1 && sys.dut.ctrl.uses_rs1) || (st == 3'd2 && sys.dut.is_mem);
    assign w_take = (st == 3'd2) && sys.dut.ctrl.branch;
    assign w_rd   = sys.dut.rd_we && (sys.dut.ir[11:7] != 5'd0);
    assign w_mem  = sys.mem_valid && (sys.mem_wstrb != 4'd0);
    logic [31:0] a_new, w_mask;
    assign a_new  = (st == 3'd1) ? sys.dut.rs : sys.dut.alu_y;
    assign w_mask = {{8{sys.mem_wstrb[3]}}, {8{sys.mem_wstrb[2]}}, {8{sys.mem_wstrb[1]}}, {8{sys.mem_wstrb[0]}}};
    always_comb outcome = {3'(sys.dut.state_next), w_pc, w_pc ? sys.dut.pc_next : 32'd0, w_ir, w_ir ? sys.mem_rdata : 32'd0,
                           w_a, w_a ? a_new : 32'd0, w_take,
                           w_take && ((sys.dut.funct3[2] ? sys.dut.alu_y[0] : (sys.dut.alu_y == 32'd0)) ^ sys.dut.funct3[0]),
                           w_rd, w_rd ? {sys.dut.ir[11:7], sys.dut.rd_data} : 37'd0,
                           sys.mem_valid, sys.mem_valid ? {sys.mem_addr, sys.mem_wstrb} : 36'd0, w_mem ? sys.mem_wdata & w_mask : 32'd0, 97'd0};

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
    // 松开之前先把原来的值放回去：always_comb 驱动的变量，松开以后会停在最后那个值上，直到输入再变一次
`define TRY(NET) \
        was = sys.dut.NET; used = 1'b0; force sys.dut.NET = junk; \
        for (int k = 0; k < 64; k++) begin junk = pick(k); #1; if (outcome !== base) used = 1'b1; end \
        junk = was; #1; release sys.dut.NET; #1; $write(" %s=%h:%0d", `"NET`", was, used); \
        if (outcome !== base) $fatal(1, "松开 %s 之后没有恢复原样", `"NET`");

    initial begin
        repeat (2) begin #5 clk = 1'b1; #5 clk = 1'b0; end
        rst = 1'b0;
        #1;
        for (int n = 0; n < 300 && !halt; n++) begin
            base = outcome;
            $write("M state=%0d next=%0d pc=%h ir=%h addr=%h wstrb=%b wdata=%h rdata=%h w_pc=%0d w_ir=%0d w_a=%0d w_take=%0d w_rd=%0d rd=%0d rd_data=%h pc_next=%h a_new=%h take=%0d alu_op=%0d done=%0d a=%h",
                   st, 3'(sys.dut.state_next), sys.dut.pc, sys.dut.ir, sys.mem_addr, sys.mem_wstrb, sys.mem_wdata, sys.mem_rdata, w_pc, w_ir, w_a, w_take, w_rd,
                   sys.dut.ir[11:7], sys.dut.rd_data, sys.dut.pc_next, a_new, sys.dut.take, sys.dut.alu_op, ret.valid, sys.dut.a);
            `TRY(rs)
            `TRY(imm)
            `TRY(alu_a)
            `TRY(alu_b)
            `TRY(alu_y)
            `TRY(load_data)
            $write("\n");
            clk = 1'b1;
            #5 clk = 1'b0;
            #5;
        end
        $finish(0);
    end
endmodule
