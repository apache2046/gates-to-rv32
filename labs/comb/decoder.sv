// N 位译码器：en 有效时，第 sel 根输出为 1，其余为 0。N 取 2 的幂
module decoder #(
    parameter  int N = 8,           // 输出有几根，例化时可以改
    localparam int W = $clog2(N)    // 编号要几位，由 N 算出来，外面不能改
) (
    input  logic         en,
    input  logic [W-1:0] sel,
    output logic [N-1:0] y
);
    always_comb begin
        y = '0;
        if (en) y[sel] = 1'b1;
    end
endmodule
