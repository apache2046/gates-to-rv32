// y = a * b + c，切两刀：乘法拆成两个小一半的，合起来，再加 c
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
    logic        v1, v2, v3;
    logic [15:0] a1, b1;
    logic [23:0] lo2, hi2;
    logic [31:0] c1, c2, c3, p3;

    always_ff @(posedge clk) begin
        if (rst) {v1, v2, v3, out_valid} <= '0;
        else     {v1, v2, v3, out_valid} <= {in_valid, v1, v2, v3};
    end

    always_ff @(posedge clk) begin
        a1  <= a;
        b1  <= b;
        c1  <= c;

        lo2 <= a1 * b1[7:0];
        hi2 <= a1 * b1[15:8];
        c2  <= c1;

        p3  <= {8'd0, lo2} + {hi2, 8'd0};
        c3  <= c2;

        y   <= p3 + c3;
    end
endmodule
