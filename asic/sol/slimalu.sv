// 瘦身的 ALU：三种移位合用一个右移器，左移靠把数据左右翻转两次
module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    // ── 加、减、比较：一个加法器，和原来一样 ──
    logic        sub, lt, ltu;
    logic [31:0] b_eff;
    logic [32:0] sum;
    assign sub   = (op == alu_pkg::ALU_SUB) || (op == alu_pkg::ALU_SLT) || (op == alu_pkg::ALU_SLTU);
    assign b_eff = b ^ {32{sub}};
    assign sum   = {1'b0, a} + {1'b0, b_eff} + {32'b0, sub};
    assign ltu   = ~sum[32];
    assign lt    = (a[31] == b[31]) ? sum[31] : a[31];

    // ── 移位：左移 = 翻转、右移、再翻转 ──
    logic        left, fill;
    logic [31:0] a_rev, right_in, right_out, out_rev, shift;
    assign left = (op == alu_pkg::ALU_SLL);
    assign fill = (op == alu_pkg::ALU_SRA) && a[31];           // 算术右移时补符号位，其余补 0
    for (genvar i = 0; i < 32; i++) begin : g_rev
        assign a_rev[i]   = a[31 - i];
        assign out_rev[i] = right_out[31 - i];
    end
    assign right_in  = left ? a_rev : a;
    assign right_out = 32'($signed({fill, right_in}) >>> b[4:0]);
    assign shift     = left ? out_rev : right_out;

    always_comb begin
        case (op)
            alu_pkg::ALU_SLL, alu_pkg::ALU_SRL, alu_pkg::ALU_SRA: y = shift;
            alu_pkg::ALU_SLT:  y = {31'b0, lt};
            alu_pkg::ALU_SLTU: y = {31'b0, ltu};
            alu_pkg::ALU_XOR:  y = a ^ b;
            alu_pkg::ALU_OR:   y = a | b;
            alu_pkg::ALU_AND:  y = a & b;
            default:           y = sum[31:0];                  // 加、减，和没有定义的操作码
        endcase
    end
endmodule
