// 同样的 a 和 b，十种写法。其中 avg_bad 藏着一个静态检查发现不了的错误
`timescale 1ns/1ps
module widths (
    input  logic [3:0] a,
    input  logic [3:0] b,
    output logic [3:0] sum4,            // 结果只留 4 位
    output logic [4:0] sum5,            // 结果留 5 位
    output logic [3:0] avg_bad,         // 平均值，写法一
    output logic [3:0] avg_ok,          // 平均值，写法二
    output logic       lt_u,            // 当无符号数比较
    output logic       lt_s,            // 当有符号数比较
    output logic [3:0] half_u,          // 右移一位，左边补 0
    output logic [3:0] half_s,          // 右移一位，左边补符号位
    output logic [7:0] wide_u,          // 扩展到 8 位，左边补 0
    output logic [7:0] wide_s           // 扩展到 8 位，左边补符号位
);
    assign sum4    = a + b;
    assign sum5    = a + b;
    assign avg_bad = (a + b) >> 1;
    assign avg_ok  = 4'(({1'b0, a} + {1'b0, b}) >> 1);
    assign lt_u    = a < b;
    assign lt_s    = $signed(a) < $signed(b);
    assign half_u  = a >> 1;
    assign half_s  = $signed(a) >>> 1;
    assign wide_u  = {4'b0000, a};
    assign wide_s  = {{4{a[3]}}, a};
endmodule
