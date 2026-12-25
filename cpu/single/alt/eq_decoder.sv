// 比较两份译码器：给它们同一条指令，“要紧的”输出只要有一处不同，diff 就是 1。
// 不要紧的有两样：非法指令的其余控制信号；没有人用的立即数。
module eq_decoder (
    input  logic [31:0]   insn,
    output rv_pkg::ctrl_t a,            // 两份译码器的输出也引出来，不同的时候好看清差在哪
    output rv_pkg::ctrl_t b,
    output logic [31:0]   imm_a,
    output logic [31:0]   imm_b,
    output logic          diff
);
    decoder_a u_a (.insn, .ctrl (a), .imm (imm_a));
    decoder_b u_b (.insn, .ctrl (b), .imm (imm_b));

    logic uses_imm;
    assign uses_imm = (a.b_sel == rv_pkg::B_IMM) && (a.reg_we || a.mem_we || a.branch);
    assign diff     = (a.illegal != b.illegal) || (!a.illegal && (a != b || (uses_imm && imm_a != imm_b)));
endmodule
