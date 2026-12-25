// N 位比较器：只做一次减法，三个答案都从减法的结果里读出来
module cmp #(
    parameter int N = 8
) (
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    output logic         eq,        // a 等于 b
    output logic         ltu,       // 当无符号数读，a < b
    output logic         lt         // 当有符号数读，a < b
);
    logic [N-1:0] diff;
    logic         carry;

    // a - b = a + ~b + 1，把最高位的进位也留下来
    assign {carry, diff} = {1'b0, a} + {1'b0, ~b} + {{N{1'b0}}, 1'b1};

    assign eq  = (diff == '0);
    assign ltu = ~carry;                                        // 没有进位 = 不够减
    assign lt  = (a[N-1] == b[N-1]) ? diff[N-1] : a[N-1];       // 同号看差的符号；异号时负的那个小
endmodule
