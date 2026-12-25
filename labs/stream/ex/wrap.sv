// 练习：给一个 start / done 接口的模块套上 valid / ready 的外壳。
// 里面的 slowsq 每次算 8 个周期，done 和 y 只出现一个周期（说明在 ../slowsq.sv 开头）。
//   · 进来的每个数都要算，结果一个不丢、次序不变
//   · 下游没有收走结果之前，结果要一直举着
//   · 两头都畅通时，平均不超过 10 个周期一个
// 现在的接法在下游停顿的时候会丢结果。
module wrap (
    input  logic        clk,
    input  logic        rst,
    input  logic        in_valid,
    output logic        in_ready,
    input  logic [7:0]  in_data,
    output logic        out_valid,
    input  logic        out_ready,
    output logic [15:0] out_data
);
    logic        start, busy, done;
    logic [15:0] y;

    slowsq u_sq (.clk(clk), .rst(rst), .start(start), .x(in_data), .busy(busy), .done(done), .y(y));

    assign in_ready  = !busy;
    assign start     = in_valid && in_ready;
    assign out_valid = done;
    assign out_data  = y;
endmodule
