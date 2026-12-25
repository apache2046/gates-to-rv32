// 直接型：样本排成一队往前走，十六个乘积在一个周期里全部加完
module fir_direct (
    input  logic               clk, rst,
    input  logic signed [15:0] x,               // 每个周期来一个样本
    output logic signed [15:0] y
);
    logic [15:0][15:0]  d;                      // 最近的十六个样本，d[0] 最新
    logic signed [31:0] sum;
    always_comb begin
        sum = '0;
        for (int k = 0; k < 16; k++) sum += fir_pkg::tap(d[k], k);
    end
    always_ff @(posedge clk) begin
        d <= rst ? '0 : {d[14:0], x};
        y <= rst ? '0 : fir_pkg::round(sum);
    end
endmodule
