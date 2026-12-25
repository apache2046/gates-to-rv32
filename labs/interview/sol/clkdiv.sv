// clkdiv 的参考答案：上升沿触发器做出高 N/2（舍去零头）个周期的波形；
// N 是奇数时，再用下降沿触发器抄一份，晚半个周期，两份相或，高电平就多出半个周期
module clkdiv #(
    parameter int N = 3
) (
    input  logic clk,
    input  logic rst,
    output logic q
);
    localparam int CW = $clog2(N);

    logic [CW-1:0] cnt;
    logic          p;                    // 高 N/2（整数除法）个周期

    always_ff @(posedge clk) begin
        if (rst)                    cnt <= '0;
        else if (cnt == CW'(N - 1)) cnt <= '0;
        else                        cnt <= cnt + 1'b1;
    end
    always_ff @(posedge clk) begin
        if (rst) p <= 1'b0;
        else     p <= (cnt < CW'(N / 2));        // 先寄存再输出：比较器的毛刺出不去
    end

    if (N % 2 == 0) begin : g_even
        assign q = p;
    end else begin : g_odd
        logic p_half;                            // 晚半个周期的同一份波形
        always_ff @(negedge clk) p_half <= p;
        assign q = p | p_half;                   // 两份的高电平有重叠，中间不会断开
    end
endmodule
