// “求解器选定、从头到尾不变的数”，两种写法。它们真的不变吗？用两种前端各读一遍（make anyconst）
module anyconst (
    input logic clk
);
    (* anyconst *) logic [3:0] a;               // 写法一：属性
    logic [3:0] b;                              // 写法二：没有初值、永远不变的寄存器
    always_ff @(posedge clk) b <= b;

    logic [3:0] a_last, b_last;                 // 上一个周期的值
    logic       started = 1'b0;                 // 第 0 个周期没有“上一个周期”
    always_ff @(posedge clk) begin
        a_last  <= a;
        b_last  <= b;
        started <= 1'b1;
    end
    always_ff @(posedge clk) if (started) begin
        assert (a == a_last);
        assert (b == b_last);
    end
endmodule
