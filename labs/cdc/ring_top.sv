// 引脚来的复位先过复位同步器，再给环形计数器用
module ring_top (
    input  logic       clk,
    input  logic       arst_n,              // 复位按钮或电源监视器给的，什么时候松开没人管
    output logic [3:0] st
);
    logic rst_n;

    rst_sync u_rst (.clk(clk), .arst_n(arst_n), .rst_n(rst_n));
    ring     u_ring (.clk(clk), .rst_n(rst_n), .st(st));
endmodule
