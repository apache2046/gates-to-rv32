// 一格的缓冲，空了才收。两个方向都被寄存器切断，但最快每两个周期过一个数
module halfbuf #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data
);
    assign in_ready = !out_valid;                  // 空着才收

    always_ff @(posedge clk) begin
        if (rst)                        out_valid <= 1'b0;
        else if (in_valid && in_ready)  out_valid <= 1'b1;
        else if (out_ready)             out_valid <= 1'b0;
    end

    always_ff @(posedge clk) begin
        if (in_valid && in_ready) out_data <= in_data;
    end
endmodule
