// 练习 clz32：数前导零（count leading zeros）。从最高位往低位看，第一个 1 之前有几个 0
//   a = 32'h0000_1234 时 n = 19；最高位是 1 时 n = 0；a 全是 0 时 n = 32
module clz32 (
    input  logic [31:0] a,
    output logic [5:0]  n
);
    // 换成你的写法
    assign n = (a == 32'd0) ? 6'd32 : 6'd0;
endmodule
