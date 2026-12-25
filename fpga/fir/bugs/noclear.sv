// 直接型，样本的那一队没有清零。FPGA 上电时触发器是 0，所以第一次开始全对
module fir_direct (
    input  logic               clk, rst,
    input  logic signed [15:0] x,               // 每个周期来一个样本
    output logic signed [15:0] y
);
    logic [15:0][15:0]  d = '0;                 // 错在这里：初值是 0，可是复位的时候没有清
    logic signed [31:0] sum;
    always_comb begin
        sum = '0;
        for (int k = 0; k < 16; k++) sum += fir_pkg::tap(d[k], k);
    end
    always_ff @(posedge clk) begin
        d <= {d[14:0], rst ? 16'd0 : x};
        y <= rst ? '0 : fir_pkg::round(sum);
    end
endmodule
