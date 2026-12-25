// 一个与门。仿真时可以带上走线的延迟：两根输入线到门口的时间不会正好一样，这里一根 0.5 ns，一根 0.1 ns。
`ifdef CDC_SIM
`timescale 1ns/1ps
`endif
module and2w (
    input  logic x,
    input  logic y,
    output logic z
);
`ifndef CDC_SIM
    assign z = x && y;
`else
    logic xw, yw;
    assign #0.5 xw = x;
    assign #0.1 yw = y;
    assign z = xw && yw;
`endif
endmodule
