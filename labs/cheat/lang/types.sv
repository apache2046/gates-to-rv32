// 类型：一上来是什么值、多少位、有没有符号、装不装得下 x。每一栏都是当场试出来的
module lang_types;
    wire w_open;                                // 没有人驱动
    wire w_x;
    assign w_x = 1'bx;

    task automatic row(input string name, input logic first, input int bits,
                       input logic neg, input logic keeps);
        string s, x;
        s = "无";
        if (neg) s = "有";
        x = "变成 0";
        if (keeps) x = "装得下";
        $display("%s\t%b\t%0d\t%s\t%s", name, first, bits, s, x);
    endtask

    // 声明一个 T 类型的变量，不赋值先看一眼；再装进 -1，小于 0 就是有符号；再装进 x，看留不留得住
    `define ROW(T) \
        begin \
            T v; \
            logic first, neg; \
            first = 1'(v); \
            v = -1; \
            neg = (v < 0); \
            v = 'x; \
            row(`"T`", first, $bits(v), neg, 1'(v) === 1'bx); \
        end

    initial begin
        `ROW(logic)
        `ROW(logic [7:0])
        `ROW(logic signed [7:0])
        `ROW(reg)
        #1 row("wire", w_open, $bits(w_open), 1'b0, w_x === 1'bx);
        `ROW(bit)
        `ROW(bit [7:0])
        `ROW(byte)
        `ROW(int)
        `ROW(integer)
        `ROW(longint)
    end
endmodule
