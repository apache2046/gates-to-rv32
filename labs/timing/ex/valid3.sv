// RGB 转灰度：y = (77 r + 150 g + 29 b + 128) / 256，三级流水。数据的三级已经写好，不用改。
//
// 要补的是跟着像素走的两个标志：
//   out_valid   这个周期的 y 有没有效
//   out_last    这个像素是不是一行里的最后一个（和 in_last 对应）
// 现在的两行 assign 让标志一步就到了门口，而数据还要走三级。
// 想一想：两个标志里，哪一个必须复位？
module valid3 (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic       in_last,
    input  logic [7:0] r,
    input  logic [7:0] g,
    input  logic [7:0] b,
    output logic       out_valid,
    output logic       out_last,
    output logic [7:0] y
);
    logic [15:0] pr, pg, pb;                 // 第 1 级之后：三个乘积
    logic [15:0] s;                          // 第 2 级之后：加起来的和

    always_ff @(posedge clk) begin
        pr <= 16'(r) * 16'd77;
        pg <= 16'(g) * 16'd150;
        pb <= 16'(b) * 16'd29;
        s  <= pr + pg + pb;
        y  <= 8'((s + 16'd128) >> 8);        // 第 3 级：四舍五入，丢掉低 8 位
    end

    // TODO：把下面两行换掉
    assign out_valid = in_valid;
    assign out_last  = in_last;
endmodule
