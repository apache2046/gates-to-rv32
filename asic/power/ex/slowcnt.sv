// 练习 slowcnt：一直在走的 32 位计数器，例如 mtime。
// 高位很少变，可是每个周期 32 只触发器都要收一次时钟。功能不变，把合计功耗降到 40 µW 以下。
// 可以用 icg 模块：icg 名字 (.clk (clk), .en (使能), .gclk (门控后的时钟));
module slowcnt (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] q
);
    always_ff @(posedge clk) begin
        if (rst) q <= 32'd0;
        else     q <= q + 32'd1;
    end
endmodule
