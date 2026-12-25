// @title assert final：到这一时刻的最末尾才下结论
// @expect ^(?![\s\S]*LATE[\s\S]*LATE)[\s\S]*LATE t=3
module tb;
    logic a = 0, b;
    assign b = ~a;
    always @(a, b) assert final (a != b) else $display("LATE t=%0t", $time);
    initial begin
        #1 a = 1;
        #1 a = 0;
        #1 force b = 1'b0;                           // 只有这一次该报
        #1 $finish;
    end
endmodule
