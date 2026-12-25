// 练习：数据总线 64 位，每拍搬 8 个字节。还有 left 个 8 字节要从 addr 开始读，这一次 burst 取几拍？
// 取得越多越好，但要守三条：
//   ① 不超过 left
//   ② 不超过 AXI4 允许的最大长度
//   ③ 不跨过 4 KB 边界（地址是 4096 的倍数的地方）
// 现在只做了第 ① 条，而且还把高位截掉了。
module split4k (
    input  logic [31:0] addr,         // 按 8 字节对齐
    input  logic [15:0] left,         // 至少 1
    output logic [7:0]  len           // AxLEN：拍数 − 1
);
    assign len = 8'(left - 16'd1);

    logic unused;
    assign unused = &{1'b0, addr};
endmodule
