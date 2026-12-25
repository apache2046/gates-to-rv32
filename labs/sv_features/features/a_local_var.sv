// @title 断言里的局部变量：记住进来的数据，几拍之后对账
module tb;
    `include "check.svh"
    `include "clock.svh"
    logic       v;
    logic [7:0] d, q1, q2, q3;
    int         fails = 0;
    assign v = (cyc >= 1 && cyc <= 10);              // 每拍都有新数据：好几次检查同时在进行
    assign d = 8'(cyc * 7);
    always @(posedge clk) begin
        q1 <= d;
        q2 <= (cyc == 5) ? 8'hEE : q1;               // 故意弄坏第 4 拍进来的那个
        q3 <= q2;
    end
    property p_pipe;
        logic [7:0] x;
        @(posedge clk) (v, x = d) |-> ##3 (q3 == x);
    endproperty
    p: assert property (p_pipe) else fails++;
    initial begin
        #158 `CHECK(fails, 1)
        `DONE
    end
endmodule
