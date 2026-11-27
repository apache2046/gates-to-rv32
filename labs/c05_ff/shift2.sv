// 两级移位寄存器：d 的值每拍往后挪一级，两拍之后出现在 q2
module shift2 (
    input  logic clk,
    input  logic d,
    output logic q1,
    output logic q2
);
    always_ff @(posedge clk) begin
        q1 <= d;
        q2 <= q1;
    end
endmodule
