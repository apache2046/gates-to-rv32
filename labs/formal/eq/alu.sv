// 改写之前的 ALU：加减和比较共用一个加法器，左移、逻辑右移、算术右移各用一个移位器。
// 操作码和 labs/alu 的 ALU 相同，这里直接写成 4 位常数
module alu (
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [3:0]  op,
    output logic [31:0] y
);
    localparam logic [3:0] SUB = 4'b1000, SLL = 4'b0001, SLT = 4'b0010, SLTU = 4'b0011,
                           XOR = 4'b0100, SRL = 4'b0101, SRA = 4'b1101, OR = 4'b0110, AND = 4'b0111;
    logic        sub, lt, ltu;
    logic [32:0] sum;

    assign sub = (op == SUB) || (op == SLT) || (op == SLTU);
    assign sum = {1'b0, a} + {1'b0, sub ? ~b : b} + 33'(sub);
    assign ltu = !sum[32];                              // 没有进位：不够减
    assign lt  = (a[31] == b[31]) ? sum[31] : a[31];    // 异号时，负的那个小

    always_comb begin
        case (op)
            SLL:     y = a << b[4:0];
            SRL:     y = a >> b[4:0];
            SRA:     y = $signed(a) >>> b[4:0];
            SLT:     y = 32'(lt);
            SLTU:    y = 32'(ltu);
            XOR:     y = a ^ b;
            OR:      y = a | b;
            AND:     y = a & b;
            default: y = sum[31:0];                     // 加（0000）、减；没有定义的操作码也当作加法
        endcase
    end
endmodule
