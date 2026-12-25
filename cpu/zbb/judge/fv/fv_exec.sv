// 第一个证明：译码器和 ALU 这一段组合逻辑，对任意指令、任意两个操作数，结果都和规范一致。
// 没有时钟，也就没有“看多少个周期”的问题：通过了就是对全部 2^96 种输入成立
module fv_exec (
    input logic [31:0] insn,        // 三个输入都由求解器任选
    input logic [31:0] a,
    input logic [31:0] b
);
    logic        illegal, writes, uses_rs1, uses_rs2;
    logic [31:0] y;
    exec_path dut (.insn (insn), .rs1_data (a), .rs2_data (b), .illegal (illegal), .writes (writes),
                   .uses_rs1 (uses_rs1), .uses_rs2 (uses_rs2), .y (y));

    logic        s_legal, s_halt, s_uses_rs1, s_uses_rs2;
    logic [4:0]  s_rd;
    logic [31:0] s_rd_data, s_next_pc, s_mem_addr, s_mem_wdata;
    logic [3:0]  s_mem_rmask, s_mem_wmask;
    rv_spec spec (.pc (32'd0), .insn (insn), .rs1_data (a), .rs2_data (b), .mem_rdata (32'd0),
                  .legal (s_legal), .halt (s_halt), .uses_rs1 (s_uses_rs1), .uses_rs2 (s_uses_rs2),
                  .rd (s_rd), .rd_data (s_rd_data), .next_pc (s_next_pc),
                  .mem_addr (s_mem_addr), .mem_rmask (s_mem_rmask), .mem_wmask (s_mem_wmask), .mem_wdata (s_mem_wdata));

    always_comb begin
        // 只看两大类运算指令；rd 不取 x0，免得“写 x0 等于没写”盖住了结果
        assume (insn[6:0] == 7'b0110011 || insn[6:0] == 7'b0010011);
        assume (insn[11:7] != 5'd0);
        e_legal: assert (illegal == !s_legal);                              // 该认的都认，不该认的都不认
        if (s_legal) begin
            e_value: assert (y == s_rd_data);                               // 结果
            e_write: assert (writes);
            e_uses:  assert (uses_rs1 == s_uses_rs1 && uses_rs2 == s_uses_rs2);
        end
    end
endmodule
