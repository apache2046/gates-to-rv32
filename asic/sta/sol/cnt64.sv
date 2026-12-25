// 练习 cnt64 的参考答案：切成四段，每一段“下次要不要进位”提前一个周期算好
module cnt64 #(
    parameter logic [63:0] RESET = 64'd0
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        en,
    output logic [63:0] q
);
    // up[k]：第 k 段以下的位现在全是 1，所以下一次加 1 时，第 k 段要跟着加
    logic [3:1] up;

    always_ff @(posedge clk) begin
        if (rst) begin
            q  <= RESET;
            up <= {&RESET[47:0], &RESET[31:0], &RESET[15:0]};
        end else if (en) begin
            q[15:0]  <= q[15:0]  + 16'd1;
            q[31:16] <= q[31:16] + 16'(up[1]);
            q[47:32] <= q[47:32] + 16'(up[2]);
            q[63:48] <= q[63:48] + 16'(up[3]);
            // 低位再加一次就全 1 了：最低位现在是 0，其余全是 1
            up[1] <= (q[15:0] == 16'hFFFE);
            up[2] <= (q[31:0] == 32'hFFFF_FFFE);
            up[3] <= (q[47:0] == 48'hFFFF_FFFF_FFFE);
        end
    end
endmodule
