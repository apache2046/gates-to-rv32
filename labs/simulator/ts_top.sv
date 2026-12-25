// 量一量 ts_gate 的延迟到底是多少纳秒
`timescale 1ns/1ps
module tb_ts;
    logic    a = 1'b0, y;
    realtime t0;

    ts_gate u (.a(a), .y(y));

    initial begin
        @(y);                          // 上电后的第一次
        t0 = $realtime;
        a  = 1'b1;
        @(y);
        $display("延迟 %0.0f ns", $realtime - t0);
        $finish(0);
    end
endmodule
