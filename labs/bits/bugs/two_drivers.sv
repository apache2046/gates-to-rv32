// 同一个 y 被两条 assign 驱动。默认声明成 wire；编译时加 -DUSE_LOGIC 就声明成 logic
`timescale 1ns/1ps
module two_drivers;
    logic a = 1'b0, b = 1'b1;
`ifdef USE_LOGIC
    logic y;
`else
    wire  y;
`endif
    assign y = a;
    assign y = b;

    initial #1 $display("a = %b，b = %b，y = %b", a, b, y);
endmodule
