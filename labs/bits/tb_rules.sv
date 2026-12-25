// 位宽和符号的规则，逐条实测：每个式子自己有几位（$bits），赋给一个 8 位的 y 之后是什么。
// 网页里的规则表就是从这份输出生成的（make rules）
`timescale 1ns/1ps
module tb_rules;
    logic [3:0] a = 4'b1100, b = 4'b0110;       // 当无符号读是 12 和 6；当有符号读是 −4 和 6
    logic       s = 1'b1;
    logic [5:0] w = 6'b100001;
    logic [7:0] y;
    logic [3:0] sum;
    logic       carry;

`define RULE(expr) y = expr; #1 $display("R %s | %0d | %b", `"expr`", $bits(expr), y);

    initial begin
        #1 $display("a = %b，b = %b，s = %b，w = %b", a, b, s, w);
        `RULE(a + b)
        `RULE({a + b})
        `RULE(a - b)
        `RULE(~a)
        `RULE({~a})
        `RULE(a << 1)
        `RULE({a << 1})
        `RULE(a > b)
        `RULE(a && b)
        `RULE(&a)
        `RULE(|a)
        `RULE({a, b})
        `RULE({2{a}})
        `RULE(s ? a : w)
        `RULE(a[3:2])
        `RULE(5'(a + b))
        `RULE(a + 1)
        `RULE(a + 1'b1)
        `RULE($signed(a))
        `RULE($signed(a) + $signed(b))
        `RULE($signed(a) + b)
        `RULE($signed(a + b))
        `RULE($signed(a) >>> 1)
        `RULE({$signed(a) >>> 1})

        // 等号左边也可以是拼接：一共 5 位，加法就按 5 位算，进位落进 carry。256 种输入都核对
        for (int i = 0; i < 256; i++) begin
            {a, b} = 8'(i);
            #1 {carry, sum} = a + b;
            #1 if (int'({carry, sum}) !== int'(a) + int'(b)) $fatal(1, "FAIL  rules：{carry, sum} = %b + %b 丢了进位", a, b);
        end
        $display("PASS  rules");
        $finish;
    end
endmodule
