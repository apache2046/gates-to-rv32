// 8 位移位寄存器
module shiftreg (
    input  logic       clk,
    input  logic       rst,
    input  logic       load,
    input  logic [7:0] d,
    input  logic       shift,
    input  logic       si,
    output logic [7:0] q,
    output logic       so
);
    always_ff @(posedge clk) begin
        if (rst)        q <= '0;
        else if (load)  q <= d;
        else if (shift) q <= {si, q[7:1]};
    end

    assign so = q[7];
endmodule
