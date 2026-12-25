// 常用的运算各写一个，对照下面 Yosys 认出来的元件
module ops (
    input  logic [7:0]  a,
    input  logic [7:0]  b,
    input  logic [2:0]  sh,
    output logic [7:0]  sum,
    output logic [8:0]  wide,
    output logic [15:0] prod,
    output logic [7:0]  shl,
    output logic [7:0]  sra,
    output logic        eq,
    output logic        ltu,
    output logic        lts,
    output logic        parity,
    output logic        both
);
    assign sum    = a + b;                      // 8 位加法器，进位没有地方放，丢掉
    assign wide   = {1'b0, a} + {1'b0, b};      // 两边各补一个 0：9 位加法器，wide[8] 是进位
    assign prod   = a * b;                      // 左边 16 位，乘法器就是 16 位，高位不会丢
    assign shl    = a << sh;                    // 移出去的位丢掉，低位补 0
    assign sra    = $signed(a) >>> sh;          // 算术右移：高位补符号位
    assign eq     = (a == b);
    assign ltu    = (a < b);                    // 无符号比较
    assign lts    = ($signed(a) < $signed(b));  // 两边都是有符号的，才按有符号比
    assign parity = ^a;                         // 缩减异或：a 里有奇数个 1 就是 1
    assign both   = (a != 8'd0) && (b != 8'd0); // 逻辑与：两边先各变成 1 位
endmodule
