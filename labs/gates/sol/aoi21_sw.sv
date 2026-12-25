// AOI21：y = ~((a & b) | c)，6 个晶体管
module aoi21_sw (
    input  logic a,
    input  logic b,
    input  logic c,
    output wire  y
);
    supply1 vdd;
    supply0 gnd;
    wire    mid, top;

    nmos n1 (y,   mid, a);     // 下半边照着式子搭：a、b 是“与”，串联
    nmos n2 (mid, gnd, b);
    nmos n3 (y,   gnd, c);     // 和 c 是“或”，并联

    pmos p3 (top, vdd, c);     // 上半边把串、并对调：c 和“a、b”那一组串联
    pmos p1 (y,   top, a);     // a、b 并联
    pmos p2 (y,   top, b);
endmodule
