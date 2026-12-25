// 看门狗的输出直接接到 a 域的异步复位脚上
module rdc_top (
    input  logic       clk,
    input  logic       rst,
    input  logic       start,
    input  logic       wdog,
    output logic [1:0] st_a,
    output logic [1:0] st_b
);
    logic a_rst_n;

    assign a_rst_n = !(rst || wdog);

    dffr #(.INIT(1'b1)) u_a0 (.clk(clk), .rst_n(a_rst_n), .d(st_a[0] && !start), .q(st_a[0]));
    dffr #(.INIT(1'b0)) u_a1 (.clk(clk), .rst_n(a_rst_n), .d(st_a[1] || start),  .q(st_a[1]));

    dffm #(.INIT(1'b1)) u_b0 (.clk(clk), .rst(rst), .d(st_a[0]), .q(st_b[0]));
    dffm #(.INIT(1'b0)) u_b1 (.clk(clk), .rst(rst), .d(st_a[1]), .q(st_b[1]));
endmodule
