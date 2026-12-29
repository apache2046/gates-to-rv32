// 八位二进制变成三位十进制数码：照定义写。
module bcd8 (
    input  logic [7:0] x,
    output logic [1:0] h,
    output logic [3:0] t,
    output logic [3:0] o
);
    assign h = 2'(x / 100);
    assign t = 4'(x / 10 % 10);
    assign o = 4'(x % 10);
endmodule
