// 几根并排的线，从一个时钟域拉到另一个。综合时就是直通。
// 仿真时可以让第 0 根比别的晚到（PLUS="+late=12"，单位 ns），模仿它在版图上绕了远路。
`ifdef CDC_SIM
`timescale 1ns/1ps
`endif
module wires #(
    parameter int W = 4
) (
    input  logic [W-1:0] a,
    output logic [W-1:0] y
);
`ifndef CDC_SIM
    assign y = a;
`else
    logic a0;
    always @(a[0]) a0 <= #(cdc_sim::late0) a[0];
    assign y = {a[W-1:1], a0};
`endif
endmodule
