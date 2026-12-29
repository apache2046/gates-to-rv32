// 瘦身的 ALU。功能和 cpu/common/alu.sv 逐位相同，用等价性检查证明。
//   · 三种移位合用一个右移器，左移靠前后各翻转一次
//   · 每一路结果由自己的一根线选，最后或起来；不用移位的时候移位器的输出是 0
module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    logic        sub, lt, ltu;
    logic [31:0] b_eff;
    logic [32:0] sum;
    assign sub   = (op == alu_pkg::ALU_SUB) || (op == alu_pkg::ALU_SLT) || (op == alu_pkg::ALU_SLTU);
    assign b_eff = b ^ {32{sub}};
    assign sum   = {1'b0, a} + {1'b0, b_eff} + {32'b0, sub};
    assign ltu   = ~sum[32];
    assign lt    = (a[31] == b[31]) ? sum[31] : a[31];

    logic        left, right, fill;
    logic [31:0] a_rev, right_in, right_out, out_rev;
    assign left  = (op == alu_pkg::ALU_SLL);
    assign right = (op == alu_pkg::ALU_SRL) || (op == alu_pkg::ALU_SRA);
    assign fill  = (op == alu_pkg::ALU_SRA) && a[31];
    for (genvar i = 0; i < 32; i++) begin : g_rev
        assign a_rev[i]   = a[31 - i];
        assign out_rev[i] = right_out[31 - i];
    end
    assign right_in  = left ? a_rev : a;
    assign right_out = 32'($signed({fill, right_in}) >>> b[4:0]);

    logic s_sum, s_xor, s_or, s_and;
    assign s_xor = (op == alu_pkg::ALU_XOR);
    assign s_or  = (op == alu_pkg::ALU_OR);
    assign s_and = (op == alu_pkg::ALU_AND);
    assign s_sum = !(left || right || s_xor || s_or || s_and || (op == alu_pkg::ALU_SLT) || (op == alu_pkg::ALU_SLTU));
    assign y = ({32{s_sum}} & sum[31:0]) | ({32{left}} & out_rev) | ({32{right}} & right_out)
             | ({32{s_xor || s_or}} & (a ^ b)) | ({32{s_or || s_and}} & (a & b))
             | {31'b0, (op == alu_pkg::ALU_SLT && lt) || (op == alu_pkg::ALU_SLTU && ltu)};
endmodule
