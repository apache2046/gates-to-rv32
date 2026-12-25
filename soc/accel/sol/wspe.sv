// 参考答案：两份权重。swap 来的那个周期 now 还没有换好，要直接用 next——这就是一条 forwarding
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
    logic [7:0]         now, next, use_w;
    logic signed [15:0] prod;
    assign use_w = swap_in ? next : now;
    assign prod  = $signed(use_w) * $signed(x_in);
    assign w_out = next;
    always_ff @(posedge clk) begin
        if (load)    next <= w_in;
        if (swap_in) now  <= next;
        x_out    <= x_in;
        swap_out <= swap_in;
        sum_out  <= sum_in + {{16{prod[15]}}, prod};
    end
endmodule
