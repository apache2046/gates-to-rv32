// y = a * b + c，切一刀：先乘，存一级，再加
module mac (
    input  logic        clk,
    input  logic        rst,
    input  logic        in_valid,
    input  logic [15:0] a,
    input  logic [15:0] b,
    input  logic [31:0] c,
    output logic        out_valid,
    output logic [31:0] y
);
    logic        v1, v2;
    logic [15:0] a1, b1;
    logic [31:0] c1, p2;

    always_ff @(posedge clk) begin
        if (rst) {v1, v2, out_valid} <= '0;
        else     {v1, v2, out_valid} <= {in_valid, v1, v2};
    end

    always_ff @(posedge clk) begin
        a1 <= a;
        b1 <= b;
        c1 <= c;

        p2 <= a1 * b1;

        y  <= p2 + c1;
    end
endmodule
