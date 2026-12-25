// 带时间的触发器，只能仿真。时间单位是皮秒，1000 ps = 1 ns。
// 沿之前 TSU 之内、或者沿之后 THD 之内，d 还在变，就算没看清，存进去的是 x
`timescale 1ps/1ps
module real_ff #(
    parameter int W   = 8,
    parameter int TCQ = 500,        // 沿之后多久，q 才换成新值
    parameter int TSU = 500,        // 沿之前，d 要提前稳定多久（建立时间）
    parameter int THD = 200         // 沿之后，d 还要保持多久（保持时间）
) (
    input  logic         clk,
    input  logic [W-1:0] d,
    output logic [W-1:0] q
);
    time t_d = 0, t_clk = 0;        // d 和 clk 最近一次变化的时刻

    always @(posedge clk) begin
        t_clk = $time;
        if ($time - t_d < TSU) q <= #(TCQ) 'x;
        else                   q <= #(TCQ) d;
    end

    always @(d) begin
        t_d = $time;
        if ($time > 0 && $time - t_clk < THD) q <= #(TCQ) 'x;
    end
endmodule
