// 电阻、电容、灯、按键：数字仿真器眼里的样子。端口 p1、p2 就是器件的 1 脚、2 脚。
// Verilog 的线不只有 0 和 1，还有强度：supply > strong > pull > weak。两边都想说了算，强的赢；一样强，是 x。
`timescale 1ns / 1ps

// 串在线里的电阻。1 kΩ 以下当成一根线；1 kΩ 起用 rtran，信号过来弱一级：strong 变成 pull。
// 电压多高、上升多快，这里都看不到，要用 SPICE。
module resistor #(
    parameter real OHMS = 1000
) (
    inout wire p1,
    inout wire p2
);
    generate
        if (OHMS < 1000) tran  t (p1, p2);
        else             rtran t (p1, p2);
    endgenerate
endmodule

// 上拉、下拉：RAIL 那只脚接在电源或地上。阻值再小也压不过芯片，所以至少弱一级；4 kΩ 起弱两级，
// 这样隔着 1 kΩ 送来的信号（pull）还压得过 10 kΩ 的上拉（weak），和真的电路一样。
// 力气只从电源那一头过来，所以写成单方向的 assign。写成双向的 rtran 也对，但是电源线会把全板的信号连成一大片，
// 随便哪根线动一下，仿真器都要把整片重算一遍，大板慢得等不起。
module pull #(
    parameter real OHMS = 10000,
    parameter int  RAIL = 1
) (
    inout wire p1,
    inout wire p2
);
    generate
        if (RAIL == 1 && OHMS < 4000)  assign (pull1, pull0) p2 = p1;
        if (RAIL == 1 && OHMS >= 4000) assign (weak1, weak0) p2 = p1;
        if (RAIL == 2 && OHMS < 4000)  assign (pull1, pull0) p1 = p2;
        if (RAIL == 2 && OHMS >= 4000) assign (weak1, weak0) p1 = p2;
    endgenerate
endmodule

// 去耦、滤波的电容，数字仿真里什么也不做；留着它，网表里的器件才一个不少
module capacitor (
    inout wire p1,
    inout wire p2
);
endmodule

// 隔直电容，两头都是信号：直流过不去，变化过得去
module coupling (
    inout wire p1,
    inout wire p2
);
    tran t (p1, p2);
endmodule

// p1 是负极（K），p2 是正极（A）：正极高、负极低才亮，接反了不亮
module led (
    inout wire p1,
    inout wire p2
);
    wire lit = (p2 === 1'b1) && (p1 === 1'b0);
endmodule

// 按键：测试台写 pressed
module button (
    inout wire p1,
    inout wire p2
);
    logic pressed = 1'b0;
    tranif1 contact (p1, p2, pressed);
endmodule
