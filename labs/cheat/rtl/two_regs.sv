// 例化：同一种模块拿来用两次，每次有自己的名字、参数和接线
module two_regs (
    input  logic        clk,
    input  logic [15:0] d,
    output logic [15:0] q
);
    logic [15:0] mid;                           // 两个实例之间的线，要自己声明

    reg_w #(.W(16)) u_a (.clk(clk), .d(d),   .q(mid));   // .端口名(外面的信号)
    reg_w #(.W(16)) u_b (.clk,      .d(mid), .q);        // 里外同名，可以省掉括号
endmodule
