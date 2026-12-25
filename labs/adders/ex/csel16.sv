// 练习：16 位选择进位加法器，每组几位由你决定
//   要求：照字面翻译成门之后，最多穿过 11 级，不超过 400 个门；不许用 +。每 4 位一组是 12 级，差一点点。
//   可以例化 ripple #(.N(几位))，端口和 csel16 一样：a、b、cin、sum、cout。
module csel16 (
    input  logic [15:0] a, b,
    input  logic        cin,
    output logic [15:0] sum,
    output logic        cout
);
    // 现在只有最低的 4 位是对的
    logic c4;
    ripple #(.N(4)) low (.a(a[3:0]), .b(b[3:0]), .cin(cin), .sum(sum[3:0]), .cout(c4));
    assign sum[15:4] = '0;
    assign cout      = c4;
endmodule
