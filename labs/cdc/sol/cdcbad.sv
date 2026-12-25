// 练习 cdcbad 的参考答案
module cdcbad (
    input  logic       clk_a,
    input  logic       rst_a,
    input  logic       a_flag,
    input  logic       a_x,
    input  logic       a_y,
    input  logic       a_req,
    input  logic [3:0] a_level,
    input  logic       clk_b,
    input  logic       rst_b,
    output logic [7:0] cnt_b,
    output logic       both_b,
    output logic       start_b,
    output logic       busy_b,
    output logic [3:0] level_b
);
    logic flag_a, x_a, y_a, both, both_a, req_a;
    and2w u_and (.x(x_a), .y(y_a), .z(both));
    always_ff @(posedge clk_a) begin
        flag_a <= a_flag;
        x_a    <= a_x;
        y_a    <= a_y;
        both_a <= both;                     // ② 先在 clk_a 域里存一级，触发器的输出没有毛刺
        req_a  <= a_req;
    end

    // ① 先过同步器，再当使能用
    logic flag_b;
    sync2 u_flag (.clk(clk_b), .d(flag_a), .q(flag_b));
    always_ff @(posedge clk_b) begin
        if (rst_b)       cnt_b <= '0;
        else if (flag_b) cnt_b <= cnt_b + 1'b1;
    end

    sync2 u_both (.clk(clk_b), .d(both_a), .q(both_b));

    // ③ 只同步一次，结果分给两处用
    logic req_b;
    sync2 u_req (.clk(clk_b), .d(req_a), .q(req_b));
    assign start_b = req_b;
    assign busy_b  = req_b;

    // ④ 任意的 4 位数，用握手送：值变了就送一次，对面收到了才更新 level_b
    logic [3:0] sent, got;
    logic       diff, take, valid_b;
    assign diff = (a_level != sent);
    always_ff @(posedge clk_a) begin
        if (rst_a)             sent <= '0;
        else if (diff && take) sent <= a_level;
    end
    cdc_hs #(.W(4)) u_level (
        .clk_a(clk_a), .rst_a(rst_a), .a_valid(diff),    .a_ready(take), .a_data(a_level),
        .clk_b(clk_b), .rst_b(rst_b), .b_valid(valid_b), .b_ready(1'b1), .b_data(got));
    always_ff @(posedge clk_b) begin
        if (rst_b)        level_b <= '0;
        else if (valid_b) level_b <= got;
    end
endmodule
