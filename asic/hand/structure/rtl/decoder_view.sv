// 从处理器的角度看译码器：没有人用的位一律抹成 0。两个译码器“看上去一样”，处理器就分不出它们。
//   illegal 为 1 时，core_trap 把其余的控制位全部清零（见 id_ctrl），所以只留 illegal 自己
//   立即数只送到 ALU 的 b 输入，b_sel 没有选它时没有人看；移位时 ALU 只看 b 的低 5 位
module view (
    input  rv_pkg::ctrl_t ctrl,
    input  logic [31:0]   imm,
    output rv_pkg::ctrl_t c,
    output logic [31:0]   i
);
    logic use_imm, shift;
    assign use_imm = !ctrl.illegal && ctrl.b_sel == rv_pkg::B_IMM;
    assign shift   = ctrl.alu_op[1:0] == 2'b01;                 // sll 0001、srl 0101、sra 1101
    always_comb begin
        c = '0;
        if (ctrl.illegal) c.illegal = 1'b1;
        else              c = ctrl;
        i = '0;
        if (use_imm) i = shift ? {27'b0, imm[4:0]} : imm;
    end
endmodule

// 证明用的外壳：译码器后面接上 view。两份各用一种译码器，端口相同
module decoder_view (
    input  logic [31:0]   insn,
    output rv_pkg::ctrl_t c,
    output logic [31:0]   i
);
    rv_pkg::ctrl_t ctrl;
    logic [31:0]   imm;
    decoder u_dec  (.insn, .ctrl, .imm);
    view    u_view (.ctrl, .imm, .c, .i);
endmodule
