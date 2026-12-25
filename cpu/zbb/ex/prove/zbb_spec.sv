// 【里程碑 3】Zbb 的规范：给出一条指令和它读到的两个值，说出它“应该”往 rd 里写什么。
// 照 cpu/tb/rv_spec.sv 的样子写：按整条指令的位模式一行一行匹配，? 是“什么都行”。
// 运算照手册的说法写，不要照抄 alu.sv：两边写法一样，错也会错得一样
module zbb_spec (
    input  logic [31:0] insn,
    input  logic [31:0] a,          // rs1 的值
    input  logic [31:0] b,          // rs2 的值
    output logic        hit,        // 是这 18 条里的一条
    output logic        uses_rs2,   // 要读 rs2
    output logic [31:0] value       // 应当写进 rd 的值
);
    always_comb begin
        hit = 1'b1; uses_rs2 = 1'b1; value = 32'd0;
        casez (insn)
        //  funct7  rs2   rs1   f3  rd    opcode
        32'b0100000_?????_?????_111_?????_0110011: value = a & ~b;      // andn
        // TODO：其余 17 行。只读 rs1 的要写 uses_rs2 = 1'b0
        default: hit = 1'b0;
        endcase
    end
endmodule
