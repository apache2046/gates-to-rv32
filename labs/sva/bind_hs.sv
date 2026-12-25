// 不改一行设计，把 hs_checker 挂到三种模块的每一个端口上。
// bind 模块名 检查器 实例名 (…)：效果等于在那个模块的 endmodule 前面加了一句例化，
// 所以括号里写的是模块*内部*的名字，参数也可以直接用它的 WIDTH。有几个实例，就挂上几份。
bind fifo hs_checker #(.WIDTH(WIDTH)) hs_in
    (.clk(clk), .rst(rst), .valid(in_valid), .ready(in_ready), .data(in_data));
bind fifo hs_checker #(.WIDTH(WIDTH)) hs_out
    (.clk(clk), .rst(rst), .valid(out_valid), .ready(out_ready), .data(out_data));

bind skid hs_checker #(.WIDTH(WIDTH)) hs_in
    (.clk(clk), .rst(rst), .valid(in_valid), .ready(in_ready), .data(in_data));
bind skid hs_checker #(.WIDTH(WIDTH)) hs_out
    (.clk(clk), .rst(rst), .valid(out_valid), .ready(out_ready), .data(out_data));

bind arb_rr hs_ports #(.N(N), .WIDTH(WIDTH)) hs_in
    (.clk(clk), .rst(rst), .valid(in_valid), .ready(in_ready), .data(in_data));
bind arb_rr hs_checker #(.WIDTH(WIDTH)) hs_out
    (.clk(clk), .rst(rst), .valid(out_valid), .ready(out_ready), .data(out_data));

// 仲裁器的输入有 N 路，每一路各挂一个
module hs_ports #(
    parameter int N     = 4,
    parameter int WIDTH = 8
) (
    input logic                    clk,
    input logic                    rst,
    input logic [N-1:0]            valid,
    input logic [N-1:0]            ready,
    input logic [N-1:0][WIDTH-1:0] data
);
    for (genvar i = 0; i < N; i++) begin : g_port
        hs_checker #(.WIDTH(WIDTH)) hs
            (.clk(clk), .rst(rst), .valid(valid[i]), .ready(ready[i]), .data(data[i]));
    end
endmodule
