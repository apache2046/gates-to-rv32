// 格式符逐个试一遍：左边是写在 $display 括号里的，中间是打印出来的
`include "lang/show.svh"
`define FMT(f, e, why) $display("\"%s\", %s\t%s\t%s", f, `"e`", $sformatf(f, e), why);
`timescale 1ns/1ps
module show_print;
    logic [7:0]        a = 8'd200, u = 8'bxxxx_xxxx, p = 8'b1010_xx01;
    logic signed [7:0] n = -8'sd5;
    logic [11:0]       w = 12'h00c;
    int                i = 42;
    real               r = 3.14159;
    string             s = "ok";
    typedef enum logic [1:0] {IDLE, RUN} state_t;
    state_t            st = RUN;

    initial begin
        #1500ps;
        `HEAD("a = 8'd200，n = -8'sd5，i 是 int，等于 42，w = 12'h00c")
        `FMT("%d", a, "十进制，左边补空格到这个位宽最长要几格：8 位是 3 格")
        `FMT("%d", n, "有符号的多一格放负号")
        `FMT("%d", i, "int 是 32 位，要 11 格")
        `FMT("%0d", i, "加个 0：有几位打几位。最常用的就是它")
        `FMT("%5d", a, "固定 5 格，靠右")
        `FMT("%-5d", a, "固定 5 格，靠左")
        `FMT("%05d", a, "固定 5 格，补 0")
        `FMT("%h", w, "十六进制，前面的 0 全都打出来：12 位是 3 个数字")
        `FMT("%0h", w, "不要前面的 0")
        `FMT("%b", a, "二进制")
        `FMT("%o", a, "八进制")
        `HEAD("r = 3.14159，s 是字符串，等于 ok，st 是枚举，等于 RUN")
        `FMT("%0.2f", r, "小数，保留两位；只能给 real 用")
        `FMT("%s", s, "字符串")
        `FMT("%6s", s, "固定 6 格，靠右；%-6s 靠左")
        `FMT("%s", st.name(), "枚举打印名字，要自己调用 name()")
        `FMT("%0d", st, "直接打印枚举，得到的是编码")
        `FMT("%c", 8'h41, "一个字符")
        `HEAD("式子当参数：位宽由式子自己决定")
        `FMT("%0d", a + a, "8 位加 8 位还是 8 位，进位丢了：200 + 200 打印成 144")
        `FMT("%0d", a + a + 0, "0 是 32 位的，整个式子就按 32 位算")
        `FMT("%0d", {a + a}, "花括号里的式子也自己定位宽")
        `HEAD("u 八位全是 x，p = 8'b1010_xx01")
        `FMT("%h", u, "小写 x：这一个数字的四位全都不知道")
        `FMT("%h", p, "大写 X：四位里有几位不知道")
        `FMT("%d", p, "十进制没办法只写一半，整个变成 X")
        `FMT("%b", p, "要看是哪一位，用 %b")
        `HEAD("时间：现在是 1.5 ns，`timescale 1ns/1ps")
        `FMT("%0d", $time, "$time 按本模块的时间单位取整，四舍五入")
        `FMT("%0t", $time, "没有设过格式，%t 按最细的精度打印：2 ns 打成 2000 ps")
        `FMT("%0t", $realtime, "$realtime 带小数，不丢")
        $timeformat(-9, 3, " ns", 0);
        `FMT("%t", $realtime, "先写一次 $timeformat(-9, 3, \" ns\", 0)：单位 10^-9 秒，3 位小数")
    end
endmodule
