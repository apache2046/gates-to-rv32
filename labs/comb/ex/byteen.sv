// 练习 byteen：把一段文字需求翻译成组合逻辑
//
// 处理器往 32 位宽的存储器里写数据，一次可以写 1、2 或 4 个字节。
//   size  ：0 写 1 个字节，1 写 2 个，2 写 4 个；3 不合法
//   addr  ：起始字节在这个字里的位置，0 到 3
//   be    ：字节使能，be[k] 为 1 表示第 k 个字节要写
//   bad   ：写 2 个字节必须从偶数位置开始，写 4 个字节必须从 0 开始；违反了，或者 size 不合法，bad 为 1
// bad 为 1 的时候，be 必须全 0：宁可不写，也不能写错地方。
module byteen (
    input  logic [1:0] size,
    input  logic [1:0] addr,
    output logic [3:0] be,
    output logic       bad
);
    always_comb begin
        be  = 4'b0000;
        bad = 1'b0;
        // 在这里写
    end
endmodule
