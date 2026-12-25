// 形式验证用的挂法。和 bind_hs.sv 只差一处：输入端的发送方由求解器扮演，规矩改成假设（SRC_ASSUME = 1）。
bind fifo hs_checker #(.WIDTH(WIDTH), .SRC_ASSUME(1'b1)) hs_in  (.clk(clk), .rst(rst), .valid(in_valid),  .ready(in_ready),  .data(in_data));
bind fifo hs_checker #(.WIDTH(WIDTH))                    hs_out (.clk(clk), .rst(rst), .valid(out_valid), .ready(out_ready), .data(out_data));
bind fifo from_reset first (.clk(clk), .rst(rst));

`ifndef NO_CONTRACT
bind skid hs_checker #(.WIDTH(WIDTH), .SRC_ASSUME(1'b1)) hs_in  (.clk(clk), .rst(rst), .valid(in_valid),  .ready(in_ready),  .data(in_data));
`endif
bind skid hs_checker #(.WIDTH(WIDTH))                    hs_out (.clk(clk), .rst(rst), .valid(out_valid), .ready(out_ready), .data(out_data));
bind skid from_reset first (.clk(clk), .rst(rst));

bind arb_rr hs_ports #(.N(N), .WIDTH(WIDTH))    hs_in  (.clk(clk), .rst(rst), .valid(in_valid),  .ready(in_ready),  .data(in_data));
bind arb_rr hs_checker #(.WIDTH(WIDTH))         hs_out (.clk(clk), .rst(rst), .valid(out_valid), .ready(out_ready), .data(out_data));
bind arb_rr from_reset first (.clk(clk), .rst(rst));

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
        hs_checker #(.WIDTH(WIDTH), .SRC_ASSUME(1'b1)) hs (.clk(clk), .rst(rst), .valid(valid[i]), .ready(ready[i]), .data(data[i]));
    end
endmodule

// 从复位开始：第一个周期 rst 为 1，之后随求解器的便
module from_reset (
    input logic clk,
    input logic rst
);
    logic first;
    initial first = 1'b1;
    always @(posedge clk) begin
        first <= 1'b0;
        if (first) assume (rst);
    end
endmodule
