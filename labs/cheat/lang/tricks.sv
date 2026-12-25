// 一行就能写完的小电路，逐个算一遍
`include "lang/show.svh"
module lang_tricks;
    logic [7:0]        x, cnt, duty;
    logic signed [7:0] n, t;
    logic [12:0]       a;
    logic [2:0]        s;
    initial begin
        x = 8'b0110_1000; s = 3'd3;
        `HEAD("x = 8'b0110_1000，s = 3'd3")
        `SHOWB(x & (x - 1'b1),       "去掉最低位的那个 1")
        `SHOWB(x & ~(x - 1'b1),      "只留下最低位的那个 1")
        `SHOWB(x != 0 && (x & (x - 1'b1)) == 0, "是不是恰好一个 1（独热，也就是 2 的幂）")
        `SHOWB({x[2:0], x[7:3]},     "循环右移 3 位：换个接法")
        `SHOWB(8'({x, x} >> s),      "循环右移 s 位，s 是变量：自己接自己，再右移")
        `SHOWB(x ^ (x >> 1),         "换成格雷码")

        a = 13'd100;
        `HEAD("a = 13'd100")
        `SHOWD(a & ~13'd7,           "向下凑成 8 的倍数：低 3 位清零")
        `SHOWD((a + 13'd7) & ~13'd7, "向上凑成 8 的倍数")
        `SHOWB(a[2:0] == 3'd0,       "是不是 8 的倍数（对齐检查）")
        `SHOWD((a + 13'd4) >> 3,     "除以 8，四舍五入：先加一半再移位")

        n = -8'sd100; t = 8'sd37;
        `HEAD("n = -8'sd100，t = 8'sd37")
        `SHOWD(n[7] ? -n : n,        "绝对值。-128 除外：8 位里没有 +128")
        `SHOWD(n > t ? n : t,        "两个里大的，都按有符号比")
        `SHOWB(n[7] != t[7],         "两个数符号相反吗")

        cnt = 8'd63; duty = 8'd64;
        `HEAD("cnt = 8'd63，duty = 8'd64")
        `SHOWB(cnt < duty,           "PWM：cnt 从 0 到 255 循环数，这一位有 64/256 的时间是 1")
    end
endmodule
