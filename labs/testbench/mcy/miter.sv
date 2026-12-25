// 和 same.sv 是一回事，只是两份电路在同一个网表里，用 mutsel 来选
module miter (
    input logic       clk,
    input logic       rst,
    input logic       in_valid,
    input logic [7:0] in_data,
    input logic       out_ready
);
    logic       a_ready, b_ready, a_valid, b_valid;
    logic [7:0] a_data, b_data;

    fifo a (.mutsel(1'b0), .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(a_ready), .in_data(in_data),
            .out_valid(a_valid), .out_ready(out_ready), .out_data(a_data));
    fifo b (.mutsel(1'b1), .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(b_ready), .in_data(in_data),
            .out_valid(b_valid), .out_ready(out_ready), .out_data(b_data));

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);
    always_comb if (started && !rst) begin
        assert (a_ready == b_ready);
        assert (a_valid == b_valid);
        assert (!a_valid || a_data == b_data);
    end
endmodule
