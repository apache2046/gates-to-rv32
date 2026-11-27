// 练习 20.1 的参考答案：把 bugs/cdc_bad.sv 里的 ①②③ 改对（make cdc-cdc_bad DUT=solutions/cdc_bad.sv）。
module cdc_bad (
    input  logic       clk_a,
    input  logic       clk_b,
    input  logic       a_flag,
    input  logic       a_x,
    input  logic       a_y,
    input  logic       a_req,
    input  logic [3:0] a_level,
    output logic [3:0] cnt_b,
    output logic       both_b,
    output logic       start_b,
    output logic       busy_b,
    output logic [3:0] level_b
);
    logic       flag_a, x_a, y_a, both_a, req_a;
    logic [3:0] level_a;
    always_ff @(posedge clk_a) begin
        flag_a  <= a_flag;
        x_a     <= a_x;
        y_a     <= a_y;
        both_a  <= x_a & y_a;           // ② 与门的结果先在 clk_a 域里存一拍：触发器的输出没有毛刺
        req_a   <= a_req;
        level_a <= a_level;
    end

    // ① 先过同步器，再进计数逻辑
    logic flag_b;
    sync2 u_flag (.clk(clk_b), .d(flag_a), .q(flag_b));
    always_ff @(posedge clk_b) cnt_b <= cnt_b + 4'(flag_b);

    // ② 同步的是 both_a
    sync2 u_both (.clk(clk_b), .d(both_a), .q(both_b));

    // ③ 只同步一次，结果分给两处用
    logic req_b;
    sync2 u_req (.clk(clk_b), .d(req_a), .q(req_b));
    assign start_b = req_b;
    assign busy_b  = req_b;

    // ④ 结构上没有变：每一位各过一个同步器。检查工具仍然会提醒。
    //    level_a 如果是一次只变一位的计数值（Gray 码），这样就是对的；
    //    如果是任意的数据，要换成握手过桥（cdc_hs）或者异步 FIFO
    for (genvar i = 0; i < 4; i++) begin : g_lvl
        sync2 u (.clk(clk_b), .d(level_a[i]), .q(level_b[i]));
    end
endmodule
