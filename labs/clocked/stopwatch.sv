// 秒表：四个模 N 计数器串起来。低一级的 carry 就是高一级的 en，所有寄存器用同一个 clk。
// DIV：多少个时钟周期算 1 毫秒（25 MHz 的时钟是 25000）；MS：1 秒等于多少毫秒（仿真时改小，跑得快）
module stopwatch #(
    parameter int DIV = 25000,
    parameter int MS  = 1000
) (
    input  logic                  clk,
    input  logic                  rst,
    input  logic                  run,      // 为 1 时走，为 0 时停
    output logic [$clog2(MS)-1:0] ms,
    output logic [5:0]            sec,
    output logic [5:0]            min
);
    logic tick, c_ms, c_sec;
    // 名字里带 unused 的线是故意不用的，Verilator 看到这个词就不会警告
    logic                   unused_c;
    logic [$clog2(DIV)-1:0] unused_q;

    modn #(.N(DIV)) u_div (.clk(clk), .rst(rst), .en(run),   .q(unused_q), .carry(tick));
    modn #(.N(MS))  u_ms  (.clk(clk), .rst(rst), .en(tick),  .q(ms),       .carry(c_ms));
    modn #(.N(60))  u_sec (.clk(clk), .rst(rst), .en(c_ms),  .q(sec),      .carry(c_sec));
    modn #(.N(60))  u_min (.clk(clk), .rst(rst), .en(c_sec), .q(min),      .carry(unused_c));
endmodule
