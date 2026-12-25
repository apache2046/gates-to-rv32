// 扩充以后的规范：RV32I 的那一份（cpu/tb/rv_spec.sv，编译时改名为 rv32i_spec）加上 zbb_spec。
// 模块名和端口都与原来的 rv_spec 相同，所以原来的验证环境一个字也不用改
module rv_spec (
    input  logic [31:0] pc, insn, rs1_data, rs2_data, mem_rdata,
    output logic        legal, halt, uses_rs1, uses_rs2,
    output logic [4:0]  rd,
    output logic [31:0] rd_data, next_pc, mem_addr,
    output logic [3:0]  mem_rmask, mem_wmask,
    output logic [31:0] mem_wdata
);
    logic        i_legal, i_halt, i_uses_rs1, i_uses_rs2, z_hit, z_uses_rs2;
    logic [4:0]  i_rd;
    logic [31:0] i_rd_data, i_next_pc, z_value;

    rv32i_spec base (
        .pc (pc), .insn (insn), .rs1_data (rs1_data), .rs2_data (rs2_data), .mem_rdata (mem_rdata),
        .legal (i_legal), .halt (i_halt), .uses_rs1 (i_uses_rs1), .uses_rs2 (i_uses_rs2),
        .rd (i_rd), .rd_data (i_rd_data), .next_pc (i_next_pc),
        .mem_addr (mem_addr), .mem_rmask (mem_rmask), .mem_wmask (mem_wmask), .mem_wdata (mem_wdata)
    );
    zbb_spec zbb (.insn (insn), .a (rs1_data), .b (rs2_data), .hit (z_hit), .uses_rs2 (z_uses_rs2), .value (z_value));

    assign legal    = i_legal || z_hit;
    assign halt     = i_halt;
    assign uses_rs1 = z_hit ? 1'b1       : i_uses_rs1;
    assign uses_rs2 = z_hit ? z_uses_rs2 : i_uses_rs2;
    assign rd       = z_hit ? insn[11:7] : i_rd;
    assign rd_data  = z_hit ? (insn[11:7] == 5'd0 ? 32'd0 : z_value) : i_rd_data;
    assign next_pc  = z_hit ? pc + 32'd4 : i_next_pc;
endmodule
