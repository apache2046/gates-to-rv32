// @title 打包结构体 struct packed：给指令的各个字段起名字
// @kind  design
`ifndef ONLY_TB
module dut (input logic [31:0] insn, output logic [4:0] rd, rs1, rs2, output logic [31:0] back);
    typedef struct packed {
        logic [6:0] funct7;
        logic [4:0] rs2, rs1;
        logic [2:0] funct3;
        logic [4:0] rd;
        logic [6:0] opcode;
    } rtype_t;
    rtype_t i, t;
    assign i   = insn;                               // 整体赋值：按位对上
    assign rd  = i.rd;
    assign rs1 = i.rs1;
    assign rs2 = i.rs2;
    always_comb begin                                // 改一个字段，再整体当成 32 位数输出
        t        = i;
        t.opcode = 7'h7F;
        back     = t;
    end
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [31:0] insn = 32'h00C5_8533, back;         // add x10, x11, x12
    logic [4:0]  rd, rs1, rs2;
    dut u (.insn(insn), .rd(rd), .rs1(rs1), .rs2(rs2), .back(back));
    initial begin
        #1 `CHECK(rd, 5'd10) `CHECK(rs1, 5'd11) `CHECK(rs2, 5'd12)
        `CHECK(back, 32'h00C5_857F)
        `DONE
    end
endmodule
`endif
