// U7：复位芯片 APX803S-29SA，SOT-23。三只脚：1 GND，2 RESET#（开漏），3 VCC。买错成 SR 型的话，1、2 两只脚是反的。
// 依据：Diodes APX803S 数据手册，DS39161 Rev. 2-2，2017-01。VCC 高过 2.93 V 以后，再把 RESET# 拉低 140 – 280 毫秒（典型 240），才松手；
// 中间电源掉下去一次，就从头再等。它只会拉低，松手以后要靠上拉电阻，所以能和复位键、烧写器共用一根线。
// 240 毫秒里什么也不发生，仿真得很快。还是嫌慢，运行时加 +quick，只等 0.5 毫秒。
`timescale 1ns/1ps
module reset_apx803s #(
    parameter realtime DELAY = 240_000_000.0
) (
    input wire p1_gnd,
    inout wire p2_reset_n,
    input wire p3_vcc
);
    logic    good = 1'b0;
    realtime delay;
    wire     on = (p3_vcc === 1'b1) && (p1_gnd === 1'b0);
    initial  delay = ($test$plusargs("quick") != 0) ? 500_000.0 : DELAY;
    assign p2_reset_n = (on && !good) ? 1'b0 : 1'bz;         // 没有电的时候它拉不动
    always begin : timer
        good = 1'b0;
        wait (on);
        #(delay) good = 1'b1;
        wait (!on);
    end
    always @(negedge on) begin                               // 等到一半电源掉了：重来
        disable timer;
        good = 1'b0;
    end
endmodule
