// 把时钟当成普通信号，用一个二选一来换
module clkmux (
    input  logic clk_a,
    input  logic clk_b,
    input  logic rst_n,
    input  logic sel,
    output logic clk_out
);
    assign clk_out = rst_n && (sel ? clk_b : clk_a);
endmodule
