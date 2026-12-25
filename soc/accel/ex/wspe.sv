// 练习 wspe：权重固定的阵列里的一个单元，换权重时不许停。
//   每个单元手里有两份权重：正在用的 now，下一组要用的 next。
//   load = 1：next 往下挪一格（w_in 从上面那个单元的 next 来，w_out 送给下面那个）。这时 now 还在用，不许动。
//   swap_in = 1：从 *这个周期* 的 x_in 开始用新的权重，也就是 next 现在的值。swap 跟着 x 往右走，一个周期一格。
//   sum_out = sum_in + 权重 × x_in，晚一个周期；x_out、swap_out 也晚一个周期。权重和 x 都是有符号数。
// 测试台用 4 × 4 个你写的单元拼成阵列，一组接一组地送，中间一个周期都不空。
module wspe (
    input  logic        clk,
    input  logic        load,
    input  logic [7:0]  w_in,
    output logic [7:0]  w_out,
    input  logic        swap_in,
    output logic        swap_out,
    input  logic [7:0]  x_in,
    output logic [7:0]  x_out,
    input  logic [31:0] sum_in,
    output logic [31:0] sum_out
);
    // 现在只有一份权重：装下一组的时候，正在算的这一组就错了
    logic [7:0]         now;
    logic signed [15:0] prod;
    assign prod  = $signed(now) * $signed(x_in);
    assign w_out = now;
    always_ff @(posedge clk) begin
        if (load) now <= w_in;
        x_out    <= x_in;
        swap_out <= swap_in;
        sum_out  <= sum_in + {{16{prod[15]}}, prod};
    end
endmodule
