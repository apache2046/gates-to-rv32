// Y1：25 MHz 有源晶振，四只脚，每只脚一个端口。通电以后要过一会儿才起振（Abracon ASE 系列：典型 1 毫秒，最多 2 毫秒）。
// 1 号脚悬空或者接高是正常工作，接低就停住，输出高阻。运行时加 +quick，起振只要 0.1 毫秒。
`timescale 1ns/1ps
module osc_25mhz #(
    parameter realtime PERIOD = 40.0,
    parameter realtime START  = 1_000_000.0
) (
    input  wire p1_enable,
    input  wire p2_gnd,
    output wire p3_out,
    input  wire p4_vdd
);
    logic    run = 1'b0, q = 1'b0;
    realtime start;
    wire     power = (p4_vdd === 1'b1) && (p2_gnd === 1'b0);
    initial  start = ($test$plusargs("quick") != 0) ? 100_000.0 : START;
    assign p3_out = (power && p1_enable !== 1'b0) ? q : 1'bz;
    always @(power)
        if (power) run <= #(start) 1'b1;
        else       run <= 1'b0;
    always begin
        wait (run);
        #(PERIOD / 2.0) q = !q && run;
    end
endmodule
