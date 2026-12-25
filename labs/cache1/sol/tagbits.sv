// 参考答案：同一个 index 上，轮流取一个固定的地址和“只有 tag 的第 k 位不同”的地址，k 从 0 到 21。
// 比较器少看第 k 位，就会把第二个当成第一个，交出错的字。
module tagbits (
    input  int          i,
    output int          count,
    output logic [31:2] pick
);
    logic [31:2] base;
    assign base  = 30'h2000_0000;
    assign count = 2 * 22 + 1;
    // 第 0、2、4 … 个是原来的地址；第 1、3、5 … 个翻掉 tag 的第 0、1、2 … 位
    assign pick  = i[0] ? base ^ (30'd1 << (8 + i / 2)) : base;
endmodule
