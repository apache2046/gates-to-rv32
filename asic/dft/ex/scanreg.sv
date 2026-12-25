// 练习 scanreg：一个能放进 scan chain 的寄存器。平时 load = 1 就存下 d；
// scan_en = 1 时不管 load 是什么，都从 scan_in 往 scan_out 的方向移一位。
// 次序：scan_in → q[0] → q[1] → … → q[W-1] → scan_out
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
    // 平时的功能已经写好了。把扫描的那条路加进来
    always_ff @(posedge clk) begin
        if (load) q <= d;
    end

    assign scan_out = 1'b0;
endmodule
