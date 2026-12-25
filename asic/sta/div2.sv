// 拿触发器的输出当时钟：half 的频率是 clk 的一半，cnt 用它来数
module div2 (
    input  logic       clk,
    input  logic       rst,
    output logic [7:0] cnt
);
    logic half;
    always_ff @(posedge clk)  half <= rst ? 1'b0 : !half;
    always_ff @(posedge half) cnt  <= rst ? 8'd0 : cnt + 8'd1;
endmodule
