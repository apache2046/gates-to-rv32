// 一个 32 位寄存器，有几种写法。用来看：多写一个复位、一个使能，每一位要多花多少面积。
module reg32 #(
    parameter int RESET  = 0,           // 0 没有复位，1 同步复位，2 异步复位
    parameter bit ENABLE = 1'b0         // 1 带写使能
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        en,
    input  logic [31:0] d,
    output logic [31:0] q
);
    logic [31:0] next;
    assign next = (ENABLE && !en) ? q : d;

    if (RESET == 0) begin : g_none
        always_ff @(posedge clk) q <= next;
    end else if (RESET == 1) begin : g_sync
        always_ff @(posedge clk)
            if (rst) q <= 32'd0;
            else     q <= next;
    end else begin : g_async
        always_ff @(posedge clk or posedge rst)
            if (rst) q <= 32'd0;
            else     q <= next;
    end
endmodule
