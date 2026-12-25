// 练习：给 tag 比较器出一串取指地址。比较的 22 位 tag 里，少比任何一位，这串地址都要让它取错字。
//
// 被测的是直接映射的 icache_dm：64 行，每行 4 个字。所以字地址（去掉低两位的 30 位）从低到高是：
//   第 0 – 1 位：行内第几个字     第 2 – 7 位：index     第 8 – 29 位：tag，它的第 k 位是字地址的第 8 + k 位
// 测试台依次取 pick(0)、pick(1)、…、pick(count - 1)，每次都和存储器里的内容核对。
module tagbits (
    input  int          i,                              // 现在要第几个地址，从 0 开始
    output int          count,                          // 一共几个，不超过 200
    output logic [31:2] pick
);
    assign count = 64;
    assign pick  = 30'h2000_0000 + 30'(i);              // 要改：顺着取 64 个字，16 行各在各的 index，什么错都碰不到
endmodule
