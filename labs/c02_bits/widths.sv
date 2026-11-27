// 位宽与符号的几个小实验（全是组合逻辑）。
// 其中 avg_bad 藏着一个 lint 发现不了的位宽错误。
module widths (
    input  logic [3:0] a,
    input  logic [3:0] b,
    output logic [3:0] sum4,       // 4 位装不下进位
    output logic [4:0] sum5,       // 5 位：进位保留
    output logic [3:0] avg_bad,    // 进位在右移之前就丢了
    output logic [3:0] avg_ok,     // 先扩成 5 位再加
    output logic       lt_u,       // 当作无符号数比较
    output logic       lt_s,       // 当作有符号数比较
    output logic [3:0] srl,        // 逻辑右移：高位补 0
    output logic [3:0] sra,        // 算术右移：高位补符号位
    output logic [7:0] zext,       // 零扩展到 8 位
    output logic [7:0] sext        // 符号扩展到 8 位
);
    assign sum4    = a + b;
    assign sum5    = a + b;
    assign avg_bad = (a + b) >> 1;
    assign avg_ok  = 4'(({1'b0, a} + {1'b0, b}) >> 1);
    assign lt_u    = a < b;
    assign lt_s    = $signed(a) < $signed(b);
    assign srl     = a >> 1;
    assign sra     = $signed(a) >>> 1;
    assign zext    = {4'b0000, a};
    assign sext    = {{4{a[3]}}, a};
endmodule
