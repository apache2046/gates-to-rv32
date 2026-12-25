// 边沿检测：存下上一拍的值，和这一拍比。脉冲宽一个周期
module edges (
    input  logic clk,
    input  logic rst,
    input  logic x,                             // 必须已经和 clk 同步，否则先过 sync2
    output logic rise,
    output logic fall
);
    logic x_q;                                  // _q：触发器的输出，也就是上一拍的 x

    always_ff @(posedge clk) begin
        if (rst) x_q <= 1'b0;
        else     x_q <= x;
    end

    assign rise =  x & ~x_q;
    assign fall = ~x &  x_q;
endmodule
