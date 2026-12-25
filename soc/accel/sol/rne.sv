// 参考答案：先向下取整，再决定要不要加 1。被移掉的那几位里，最高的一位是“半格”，其余的合起来问一句“还有没有”
module rne (
    input  logic [31:0] acc,
    input  logic [4:0]  shift,
    output logic [31:0] out
);
    logic [31:0] down, below;
    logic        half, rest;
    assign down  = 32'($signed(acc) >>> shift);
    assign below = (32'd1 << (shift - 5'd1)) - 32'd1;     // 半格下面的那些位
    assign half  = acc[shift - 5'd1];
    assign rest  = |(acc & below);
    // 不到半格：不加。超过半格：加 1。正好半格：down 是奇数才加，加完就是偶数
    assign out   = down + {31'd0, half && (rest || down[0])};
endmodule
