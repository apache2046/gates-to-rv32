// 练习 ★★：clk_a 域的四样东西送到 clk_b 域，四处都写错了。普通仿真里它一切正常。
// 逐处改对。可以用的零件：sync2（两级同步器），cdc_hs（握手过桥）。端口不要改。
// 约定：a_level 是一个任意的 4 位数，隔 20 个 clk_a 周期以上才变一次；level_b 晚一点跟上没有关系，但不许出现从来没有过的值。
module cdcbad (
    input  logic       clk_a,
    input  logic       rst_a,
    input  logic       a_flag,              // 一位电平
    input  logic       a_x,
    input  logic       a_y,
    input  logic       a_req,               // 一位电平
    input  logic [3:0] a_level,
    input  logic       clk_b,
    input  logic       rst_b,
    output logic [7:0] cnt_b,               // flag 为 1 的 clk_b 周期数
    output logic       both_b,              // x 和 y 同时为 1
    output logic       start_b,             // 这两个都是 req：给两处逻辑用，必须一直相同
    output logic       busy_b,
    output logic [3:0] level_b
);
    // clk_a 域的寄存器
    logic       flag_a, x_a, y_a, req_a;
    logic [3:0] level_a;
    always_ff @(posedge clk_a) begin
        flag_a  <= a_flag;
        x_a     <= a_x;
        y_a     <= a_y;
        req_a   <= a_req;
        level_a <= a_level;
    end

    // ①
    always_ff @(posedge clk_b) begin
        if (rst_b)       cnt_b <= '0;
        else if (flag_a) cnt_b <= cnt_b + 1'b1;
    end

    // ②  and2w 是一个与门，仿真时带走线延迟
    logic both;
    and2w u_and  (.x(x_a), .y(y_a), .z(both));
    sync2 u_both (.clk(clk_b), .d(both), .q(both_b));

    // ③
    sync2 u_req1 (.clk(clk_b), .d(req_a), .q(start_b));
    sync2 u_req2 (.clk(clk_b), .d(req_a), .q(busy_b));

    // ④
    for (genvar i = 0; i < 4; i++) begin : g_level
        sync2 u (.clk(clk_b), .d(level_a[i]), .q(level_b[i]));
    end

    logic unused;
    assign unused = rst_a;
endmodule
