// 想在每个时钟沿交换 a 和 b
module swap_bad (
    input  logic       clk,
    input  logic       load,
    input  logic [7:0] x,
    input  logic [7:0] y,
    output logic [7:0] a,
    output logic [7:0] b
);
    always_ff @(posedge clk) begin
        if (load) begin
            a = x;
            b = y;
        end else begin
            a = b;
            b = a;
        end
    end
endmodule
