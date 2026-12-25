// 练习 scanreg 的参考答案
module scanreg #(
    parameter int W = 4
) (
    input  logic         clk,
    input  logic         load,
    input  logic [W-1:0] d,
    output logic [W-1:0] q,
    input  logic         scan_en,
    input  logic         scan_in,
    output logic         scan_out
);
    always_ff @(posedge clk) begin
        if (scan_en)   q <= {q[W-2:0], scan_in};      // 扫描优先：测试机要能不受 load 的影响
        else if (load) q <= d;
    end

    assign scan_out = q[W-1];
endmodule
