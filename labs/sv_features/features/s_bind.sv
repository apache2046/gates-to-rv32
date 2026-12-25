// @title bind：不改设计，把检查器挂进去
module counter (input logic clk, output logic wrap);
    logic [2:0] n;                                   // 内部信号
    initial n = 0;
    always @(posedge clk) n <= n + 3'd1;
    assign wrap = (n == 3'd7);
endmodule

module watcher (input logic clk, input logic [2:0] value);
    int seen = 0;
    always @(posedge clk) if (value == 3'd5) seen++;
endmodule

bind counter watcher w (.clk(clk), .value(n));       // 端口接的是 counter 里面的 n

module tb;
    `include "check.svh"
    logic clk = 0, wrap;
    counter u (.clk(clk), .wrap(wrap));
    always #5 clk = ~clk;
    initial begin
        #200 `CHECK(u.w.seen, 2)                     // 20 拍里 n 等于 5 两次
        `DONE
    end
endmodule
