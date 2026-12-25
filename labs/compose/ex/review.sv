// 两路风扇的控制器：duty 定转速；过热了就全速转，并数一数已经过热了几秒。它能编译，也能转。请你评审
`define FULL 255
module sync2 (
    input  logic clk,
    input  logic d,
    output logic q
);
    logic mid;
    always_ff @(posedge clk) begin
        mid <= d;
        q   <= mid;
    end
endmodule

module fan_ctrl #(
    parameter int N_FAN  = 2,                   // 几路风扇
    parameter int SEL_W  = $clog2(N_FAN),       // 风扇编号要几位
    parameter int CLK_HZ = 25_000_000           // 时钟频率
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             hot,               // 温度开关送来的，和 clk 没有关系
    input  logic             wr,
    input  logic [SEL_W-1:0] sel,
    input  logic [7:0]       wdata,
    output logic [N_FAN-1:0] fan,
    output logic [7:0]       seconds
);
    /* verilator lint_off UNUSEDSIGNAL */
    logic [7:0]  duty0, duty1;                  // 两路风扇的转速
    logic [7:0]  want0, want1;                  // 现在该用的转速
    logic [7:0]  pwm_cnt;
    logic [31:0] cycle;
    logic        tick, hot_s;

    sync2 u_sync (clk, hot, hot_s);

    always_ff @(posedge clk) begin
        if (rst) begin
            duty0 <= 8'd0;
            duty1 <= 8'd0;
        end else if (wr) begin
            if (sel == 1'd0) duty0 <= wdata;
            if (sel == 1'd1) duty1 <= wdata;
        end
    end

    // 过热的时候全速转
    always_comb begin
        if (hot_s) want0 = `FULL;
        else if (duty0 != 8'd0) want0 = duty0;
    end
    assign want1 = hot_s ? `FULL : duty0;

    always_ff @(posedge clk) pwm_cnt = rst ? 8'd0 : pwm_cnt + 8'd1;

    always_ff @(posedge clk) begin
        fan[0] <= (pwm_cnt < want0);
        fan[1] <= (pwm_cnt < want1);
    end
    // always_ff @(posedge clk) fan <= {2{pwm_cnt[7]}};

    // 过热了几秒：每秒来一个 tick
    assign tick = (cycle == 32'd24_999_999);
    always_ff @(posedge clk) begin
        if (rst || tick) cycle <= 32'd0;
        else             cycle <= cycle + 32'd1;
    end

    always_ff @(posedge clk) begin
        if (rst || !hot_s) seconds <= 8'd0;
        else if (tick)     seconds <= seconds + 8'd1;
    end
endmodule
