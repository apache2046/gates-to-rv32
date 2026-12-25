// 宽变窄：收一个宽的数，从低位开始，分 N 次送出去，每次 WIDTH 位
module narrow #(
    parameter int WIDTH = 8,
    parameter int N     = 4                       // 不小于 2
) (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    output logic               in_ready,
    input  logic [N*WIDTH-1:0] in_data,
    output logic               out_valid,
    input  logic               out_ready,
    output logic [WIDTH-1:0]   out_data
);
    localparam int CW = $clog2(N + 1);
    logic [CW-1:0]      left;                     // 还剩几份没有送
    logic [N*WIDTH-1:0] rest;

    assign out_valid = (left != '0);
    assign out_data  = rest[WIDTH-1:0];
    assign in_ready  = (left == '0) || (left == CW'(1) && out_ready);    // 送完了，或者最后一份正好被取走

    always_ff @(posedge clk) begin
        if (rst)                         left <= '0;
        else if (in_valid && in_ready)   left <= CW'(N);
        else if (out_valid && out_ready) left <= left - 1'b1;
    end

    always_ff @(posedge clk) begin
        if (in_valid && in_ready)        rest <= in_data;
        else if (out_valid && out_ready) rest <= {WIDTH'(0), rest[N*WIDTH-1:WIDTH]};
    end
endmodule
