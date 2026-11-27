// 四种常见的跨时钟域写法错误，放在一个模块里给检查工具看（make cdc-cdc_bad DUT=bugs/cdc_bad.sv）。
// 这个模块在普通仿真里没有任何异常。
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

    // ① 没有同步器：clk_a 域的 flag_a 直接进了 clk_b 域的计数逻辑
    always_ff @(posedge clk_b) cnt_b <= cnt_b + 4'(flag_a);

    // ② 先做了与，再同步：x_a、y_a 同一拍一个变 0、一个变 1 时，与门的输出会冒出一个毛刺，可能正好被采到
    sync2 u_both (.clk(clk_b), .d(x_a & y_a), .q(both_b));

    // ③ 同一个信号同步了两次，两处各用各的：两份结果可能差一拍，start_b 和 busy_b 会对不上
    sync2 u_req1 (.clk(clk_b), .d(req_a), .q(start_b));
    sync2 u_req2 (.clk(clk_b), .d(req_a), .q(busy_b));

    // ④ 一个多位的二进制数，一位一位分别同步
    for (genvar i = 0; i < 4; i++) begin : g_lvl
        sync2 u (.clk(clk_b), .d(level_a[i]), .q(level_b[i]));
    end
endmodule
