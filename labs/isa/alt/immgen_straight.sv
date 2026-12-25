// 假想的另一种编码：B、J 型的立即数不打散，字段按次序排好，用的时候整个左移一位。
// 人读起来方便。这不是 RISC-V，只用来比一比电路的大小
module immgen (
    input  logic [31:7] insn,
    input  logic [2:0]  fmt,        // 0 = I，1 = S，2 = B，3 = U，4 = J
    output logic [31:0] imm
);
    always_comb begin
        case (fmt)
            3'd0:    imm = {{20{insn[31]}}, insn[31:20]};
            3'd1:    imm = {{20{insn[31]}}, insn[31:25], insn[11:7]};
            3'd2:    imm = {{19{insn[31]}}, insn[31:25], insn[11:7], 1'b0};
            3'd3:    imm = {insn[31:12], 12'b0};
            default: imm = {{11{insn[31]}}, insn[31:12], 1'b0};
        endcase
    end
endmodule
