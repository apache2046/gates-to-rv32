// 练习 5.1 参考答案
module rise (
    input  logic clk,
    input  logic rst,
    input  logic d,
    output logic pulse
);
    logic d_prev;

    always_ff @(posedge clk) begin
        if (rst) d_prev <= 1'b0;
        else     d_prev <= d;
    end

    assign pulse = d & ~d_prev;
endmodule
