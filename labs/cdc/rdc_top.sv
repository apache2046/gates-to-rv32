// 只有一个时钟，但有两个复位域：a 域可以被看门狗单独复位，b 域一直在工作，每个周期抄一份 a 域的状态。
// 看门狗什么时候喊复位，和 clk 没有关系。这里让它先过同步器，复位的开始和结束就都跟着 clk 走。
module rdc_top (
    input  logic       clk,
    input  logic       rst,                 // 全局复位，和 clk 同步
    input  logic       start,               // a 域：从 IDLE 去 BUSY
    input  logic       wdog,                // 1：把 a 域复位。异步
    output logic [1:0] st_a,                // {BUSY, IDLE}，独热
    output logic [1:0] st_b                 // b 域抄的一份：晚一个周期，也应当是独热的
);
    logic wdog_s, a_rst_n;

    sync2 u_sync (.clk(clk), .d(wdog), .q(wdog_s));

    always_ff @(posedge clk) a_rst_n <= !(rst || wdog_s);

    dffr #(.INIT(1'b1)) u_a0 (.clk(clk), .rst_n(a_rst_n), .d(st_a[0] && !start), .q(st_a[0]));
    dffr #(.INIT(1'b0)) u_a1 (.clk(clk), .rst_n(a_rst_n), .d(st_a[1] || start),  .q(st_a[1]));

    dffm #(.INIT(1'b1)) u_b0 (.clk(clk), .rst(rst), .d(st_a[0]), .q(st_b[0]));
    dffm #(.INIT(1'b0)) u_b1 (.clk(clk), .rst(rst), .d(st_a[1]), .q(st_b[1]));
endmodule
