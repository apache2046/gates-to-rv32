// 每 4 个字节一包：先送出这一包的校验和，再送 4 个字节本身。
// 一份数据分两路：一路进 FIFO 等着，一路去求和；出口先要校验和，再从 FIFO 里取数据。
module sumfirst #(
    parameter int DEPTH = 4                       // 等着的那一路有多深
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    output logic       in_ready,
    input  logic [7:0] in_data,
    output logic       out_valid,
    input  logic       out_ready,
    output logic [7:0] out_data
);
    logic        a_valid, a_ready, b_valid, b_ready;
    logic [7:0]  a_data, b_data;
    logic        q_valid, q_ready, w_valid, w_ready;
    logic [7:0]  q_data;
    logic [31:0] w_data;
    logic [2:0]  k;                               // 0：该送校验和；1 – 4：该送第几个字节

    fork2 #(.WIDTH(8)) u_fork (.clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_data(in_data),
                               .a_valid(a_valid), .a_ready(a_ready), .a_data(a_data),
                               .b_valid(b_valid), .b_ready(b_ready), .b_data(b_data));

    fifo_cnt #(.WIDTH(8), .DEPTH(DEPTH)) u_wait (.clk(clk), .rst(rst), .in_valid(a_valid), .in_ready(a_ready), .in_data(a_data),
                                                 .out_valid(q_valid), .out_ready(q_ready), .out_data(q_data), .count());

    widen #(.WIDTH(8), .N(4)) u_word (.clk(clk), .rst(rst), .in_valid(b_valid), .in_ready(b_ready), .in_data(b_data),
                                      .out_valid(w_valid), .out_ready(w_ready), .out_data(w_data));

    always_comb begin
        if (k == 3'd0) begin
            out_valid = w_valid;
            out_data  = w_data[7:0] + w_data[15:8] + w_data[23:16] + w_data[31:24];
        end else begin
            out_valid = q_valid;
            out_data  = q_data;
        end
    end
    assign w_ready = out_ready && (k == 3'd0);
    assign q_ready = out_ready && (k != 3'd0);

    always_ff @(posedge clk) begin
        if (rst)                         k <= 3'd0;
        else if (out_valid && out_ready) k <= (k == 3'd4) ? 3'd0 : k + 1'b1;
    end
endmodule
