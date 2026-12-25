// 用 4 个晶体管搭一个与非门：y = ~(a & b)
// pmos、nmos 是语言自带的“开关”，括号里依次是：输出端、输入端、栅极
module nand_sw (
    input  logic a,
    input  logic b,
    output wire  y
);
    supply1 vdd;               // 电源，永远是 1
    supply0 gnd;               // 地，永远是 0
    wire    mid;               // 两个 N 管之间的那一点

    pmos p1 (y, vdd, a);       // 上半边：两个 P 管并联，a、b 有一个是 0 就通
    pmos p2 (y, vdd, b);

    nmos n1 (y,   mid, a);     // 下半边：两个 N 管串联，a、b 都是 1 才通
    nmos n2 (mid, gnd, b);
endmodule
