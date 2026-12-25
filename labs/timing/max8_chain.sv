// 八个 8 位数里最大的一个，一个接一个地比：最后一个数只比一次，第一个数的结果要过七级
module max8 (
    input  logic        clk,
    input  logic [63:0] x,          // 八个数拼在一起，x[7:0] 是第 0 个
    output logic [7:0]  y
);
    logic [63:0] q;
    logic [7:0]  best;
    always_ff @(posedge clk) q <= x;

    always_comb begin
        best = q[7:0];
        for (int i = 1; i < 8; i++)
            if (q[8*i +: 8] > best) best = q[8*i +: 8];
    end

    always_ff @(posedge clk) y <= best;
endmodule
