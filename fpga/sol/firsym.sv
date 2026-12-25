// 十六抽头的滤波器，系数左右对称：第 k 个和第 15 − k 个一样大。八个乘法器：先把用同一个系数的两个样本加起来，再乘
//   输出必须和 fir/ 里的模型逐位相同，晚几个周期都行；复位以后要和从来没有用过一样
module firsym (
    input  logic               clk, rst,
    input  logic signed [15:0] x,               // 每个周期来一个样本，Q1.15
    output logic signed [15:0] y
);
    // 第 7 个到第 0 个。第 8 – 15 个和它们一样，只是倒过来
    localparam logic [127:0] COEF = {16'd4057, 16'd3751, 16'd3186, 16'd2448, 16'd1648, 16'd910, 16'd345, 16'd39};
    logic [15:0][15:0]  d;                      // 最近的十六个样本，d[0] 最新
    logic signed [31:0] sum;
    logic signed [16:0] pair;                   // 两个 16 位的数相加，要 17 位
    always_comb begin
        sum = 32'sd16384;                       // 半格：最后右移 15 位的时候，就成了四舍五入
        for (int k = 0; k < 8; k++) begin
            pair = 17'($signed(d[k])) + 17'($signed(d[15 - k]));
            sum += 32'(pair) * 32'($signed(COEF[16 * k +: 16]));
        end
    end

    always_ff @(posedge clk) begin
        d <= rst ? '0 : {d[14:0], x};
        y <= rst ? '0 : 16'(sum >>> 15);
    end
endmodule
