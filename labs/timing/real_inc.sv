// 一段要花时间的组合逻辑（这里是加 1），只能仿真。
// 输入变了之后，过 TMIN 输出开始乱动，过 TMAX 才稳定成新值
`timescale 1ps/1ps
module real_inc #(
    parameter int W    = 8,
    parameter int TMIN = 1000,
    parameter int TMAX = 6000
) (
    input  logic [W-1:0] a,
    output logic [W-1:0] y
);
    always @(a) begin
        y <= #(TMIN) 'x;
        y <= #(TMAX) a + 1'b1;
    end
endmodule
