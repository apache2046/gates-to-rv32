// 练习 2.2 参考答案：四个字节的切片按相反的顺序拼回去。
module bswap32 (
    input  logic [31:0] d,
    output logic [31:0] y
);
    assign y = {d[7:0], d[15:8], d[23:16], d[31:24]};
endmodule
