// 同一个从 0 数到 15 的计数器，换三种编码，输出要驱动很长的线。
// CODE = 0 二进制：0111 → 1000 一次翻四位
// CODE = 1 格雷码：相邻两个数只差一位
// CODE = 2 独热码：16 根线，每次一根变 0、一根变 1
module count_code #(
    parameter  int CODE = 0,
    localparam int W    = (CODE == 2) ? 16 : 4
) (
    input  logic         clk,
    input  logic         rst,
    output logic [W-1:0] q
);
    if (CODE == 2) begin : g_onehot
        always_ff @(posedge clk) q <= rst ? W'(1) : {q[W-2:0], q[W-1]};
    end else if (CODE == 1) begin : g_gray
        logic [3:0] bin, bin_next;
        assign bin_next = bin + 4'd1;
        always_ff @(posedge clk) begin
            bin <= rst ? 4'd0 : bin_next;
            q   <= rst ? 4'd0 : bin_next ^ (bin_next >> 1);         // 直接从触发器送出去，线上没有毛刺
        end
    end else begin : g_binary
        always_ff @(posedge clk) q <= rst ? 4'd0 : q + 4'd1;
    end
endmodule
