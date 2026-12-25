// 引脚来的复位直接接到环形计数器的四只触发器上
module ring_top (
    input  logic       clk,
    input  logic       arst_n,
    output logic [3:0] st
);
    ring u_ring (.clk(clk), .rst_n(arst_n), .st(st));
endmodule
