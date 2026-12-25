// 用 4 个晶体管搭一个与非门：y = ~(a & b)
module nand_sw (
    input  logic a,
    input  logic b,
    output wire  y
);
    supply1 vdd;
    supply0 gnd;
    wire    top, mid;

    pmos p1 (top, vdd, a);     // 上半边：两个 P 管一上一下串起来
    pmos p2 (y,   top, b);

    nmos n1 (y,   mid, a);     // 下半边：两个 N 管串联
    nmos n2 (mid, gnd, b);
endmodule
