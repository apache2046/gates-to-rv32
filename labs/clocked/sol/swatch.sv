// 能用的秒表。显示 分分:秒秒.百分秒，六位十进制，每位一个 4 位的输出
module swatch #(
    parameter int DIV = 250000           // 多少个时钟周期算 0.01 秒（25 MHz 的时钟）
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       ss,
    input  logic       clr,
    output logic [3:0] m1, m0,           // 分：十位、个位
    output logic [3:0] s1, s0,           // 秒：十位、个位
    output logic [3:0] c1, c0            // 百分秒：十位、个位
);
    logic run;
    always_ff @(posedge clk) begin
        if (rst)     run <= 1'b0;
        else if (ss) run <= ~run;
    end

    // 清零就是让所有计数器复位，run 不在其中，所以走还是停不受影响
    logic zero;
    assign zero = rst || clr;

    // 每一级的 carry 就是高一级的 en。分频器也要清零，不然清零后的第一个 0.01 秒会短一截
    logic                   tick, k0, k1, k2, k3, k4, unused_c;
    logic [$clog2(DIV)-1:0] unused_q;
    modn #(.N(DIV)) u_div (.clk(clk), .rst(zero), .en(run), .q(unused_q), .carry(tick));
    modn #(.N(10), .W(4)) u_c0 (.clk(clk), .rst(zero), .en(tick), .q(c0), .carry(k0));
    modn #(.N(10), .W(4)) u_c1 (.clk(clk), .rst(zero), .en(k0), .q(c1), .carry(k1));
    modn #(.N(10), .W(4)) u_s0 (.clk(clk), .rst(zero), .en(k1), .q(s0), .carry(k2));
    modn #(.N(6),  .W(4)) u_s1 (.clk(clk), .rst(zero), .en(k2), .q(s1), .carry(k3));
    modn #(.N(10), .W(4)) u_m0 (.clk(clk), .rst(zero), .en(k3), .q(m0), .carry(k4));
    modn #(.N(6),  .W(4)) u_m1 (.clk(clk), .rst(zero), .en(k4), .q(m1), .carry(unused_c));
endmodule
