// 8 位计数器：第一个从 RTL 走到版图的设计。
// 故意选得很小：最后的版图里一共几十个标准单元，每一个都能指着图说出它是干什么的。
module counter (
    input  logic       clk,
    input  logic       rst,     // 同步复位，高有效
    input  logic       en,      // 为 1 的那一拍才加 1
    output logic [7:0] q
);
    always_ff @(posedge clk) begin
        if (rst)     q <= 8'd0;
        else if (en) q <= q + 8'd1;
    end
endmodule
