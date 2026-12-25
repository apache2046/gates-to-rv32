// 立即数拼装：把散在指令里的几段接回原来的位置，再做符号扩展。只有连线和选择器
module immgen (
    input  logic [31:7] insn,       // 低 7 位是 opcode，这里用不到
    input  logic [2:0]  fmt,        // 哪一种格式：0 = I，1 = S，2 = B，3 = U，4 = J
    output logic [31:0] imm
);
    always_comb begin
        case (fmt)
            3'd0:    imm = {{20{insn[31]}}, insn[31:20]};
            3'd1:    imm = {{20{insn[31]}}, insn[31:25], insn[11:7]};
            3'd2:    imm = {{20{insn[31]}}, insn[7], insn[30:25], insn[11:8], 1'b0};
            3'd3:    imm = {insn[31:12], 12'b0};
            default: imm = {{12{insn[31]}}, insn[19:12], insn[20], insn[30:21], 1'b0};
        endcase
    end
endmodule
