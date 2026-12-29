// 除以常数变成乘法：除以 10 是乘 205 再右移 11 位。
module bcd8 (
    input  logic [7:0] x,
    output logic [1:0] h,
    output logic [3:0] t,
    output logic [3:0] o
);
    logic [4:0] q;
    assign q = 5'((x * 16'd205) >> 11);
    assign o = 4'(x - q * 10);
    assign h = 2'((q * 10'd13) >> 7);
    assign t = 4'(q - h * 10);
endmodule
