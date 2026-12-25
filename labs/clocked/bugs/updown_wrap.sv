// 4 位加减计数器：可以装入初值
module updown (
    input  logic       clk,
    input  logic       rst,
    input  logic       load,
    input  logic [3:0] d,
    input  logic       en,
    input  logic       up,
    output logic [3:0] q
);
    always_ff @(posedge clk) begin
        if (rst)           q <= 4'd0;
        else if (load)     q <= d;
        else if (en && up) q <= q + 4'd1;
        else if (en)       q <= q - 4'd1;
    end
endmodule
