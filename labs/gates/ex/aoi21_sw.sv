// 练习 aoi21_sw：用 6 个晶体管搭出 y = ~((a & b) | c)
// pmos / nmos 的括号里依次是：输出端、输入端、栅极。中间的连线用 wire 声明
module aoi21_sw (
    input  logic a,
    input  logic b,
    input  logic c,
    output wire  y
);
    supply1 vdd;
    supply0 gnd;

    nmos n3 (y, gnd, c);       // c = 1 时把 y 拉到 0。还差 5 个
endmodule
