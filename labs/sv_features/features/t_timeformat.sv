// @title 时间单位与 %t：timeunit、$timeformat、$realtime
module tb;
    timeunit 1ns; timeprecision 1ps;
    `include "check.svh"
    string s;
    initial begin
        #1.5;
        `CHECK(($realtime == 1.5), 1'b1)
        `CHECK($time, 64'd2)                         // $time 取整到 1 ns
        $timeformat(-9, 2, " ns", 10);
        s = $sformatf("%t", $realtime);
        `CHECKS(s, "   1.50 ns")
        `DONE
    end
endmodule
