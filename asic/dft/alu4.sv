// 4 位的小 ALU，这一章前半的被测电路。
// 11 位输入只有 2048 种组合，能全部试一遍，正好用来核对故障仿真器和 SAT 的结论
module alu4 (
    input  logic [3:0] a,
    input  logic [3:0] b,
    input  logic [2:0] op,
    output logic [3:0] y,
    output logic       cout,       // 加法的进位；减法时为 1 表示够减
    output logic       zero        // y 是不是 0
);
    logic       sub;
    logic [4:0] sum;

    assign sub = (op == 3'd1) || (op == 3'd2);
    assign sum = {1'b0, a} + {1'b0, sub ? ~b : b} + {4'b0, sub};

    always_comb begin
        case (op)
            3'd0, 3'd1: y = sum[3:0];                       // 加、减
            3'd2:       y = {3'b0, ~sum[4]};                // a < b（无符号）
            3'd3:       y = a & b;
            3'd4:       y = a | b;
            3'd5:       y = a ^ b;
            3'd6:       y = a << b[1:0];
            default:    y = a >> b[1:0];
        endcase
    end

    assign cout = sum[4];
    assign zero = (y == 4'd0);
endmodule
