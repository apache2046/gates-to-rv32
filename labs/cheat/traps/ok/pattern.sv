module t (input logic clk, rst, input logic [7:0] d, output logic [7:0] y);
    logic [3:0][7:0] m;
    always_ff @(posedge clk) if (rst) m <= '0; else m[0] <= d;
    assign y = m[0];
endmodule
