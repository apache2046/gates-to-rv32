// 用 4 个晶体管搭一个与非门：y = ~(a & b)
module nand_sw (
    input  logic a,
    input  logic b,
    output wire  y
);
    supply1 vdd;
    supply0 gnd;

    pmos p1 (y, vdd, a);       // 上半边：两个 P 管并联
    pmos p2 (y, vdd, b);

    nmos n1 (y, gnd, a);       // 下半边：两个 N 管也并联
    nmos n2 (y, gnd, b);
endmodule
