// 一个双向引脚：oe 为 1 时把 out 送到引脚上；oe 为 0 时“松手”，引脚由外面的器件驱动。
// 不管谁在驱动，in 都是从引脚上读回来的值。
// pad 是 inout（双向），必须声明成 wire：驱动它的可能不止一个。
module tripad (
    input  logic out,
    input  logic oe,
    inout  wire  pad,
    output logic in
);
    assign pad = oe ? out : 1'bz;       // 三态门：oe 为 0 时输出 z，等于没接
    assign in  = pad;
endmodule
