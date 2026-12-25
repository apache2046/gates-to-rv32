// 展开器的第一版：只认三条指令，其余一律报 bad。端口和最后的 cpu/sys/rtl/rvc.sv 一样。
module rvc (
    input  logic [15:0] c,
    output logic [31:0] insn,
    output logic        bad
);
    logic [4:0]  rd, rs2;
    logic [11:0] imm6;                      // 6 位的立即数：第 12 位是符号，扩展到 12 位
    assign rd   = c[11:7];
    assign rs2  = c[6:2];
    assign imm6 = {{7{c[12]}}, c[6:2]};

    always_comb begin
        insn = 32'd0;
        bad  = 1'b1;
        case ({c[1:0], c[15:13]})
            5'b01_000: begin                // c.addi rd, imm  =  addi rd, rd, imm
                insn = {imm6, rd, 3'b000, rd, 7'b0010011};
                bad  = 1'b0;
            end
            5'b01_010: begin                // c.li rd, imm  =  addi rd, x0, imm
                insn = {imm6, 5'd0, 3'b000, rd, 7'b0010011};
                bad  = 1'b0;
            end
            5'b10_100: begin                // c.mv rd, rs2  =  add rd, x0, rs2
                insn = {7'd0, rs2, 5'd0, 3'b000, rd, 7'b0110011};
                bad  = c[12] || rs2 == 5'd0;
            end
            default: ;
        endcase
    end
endmodule
