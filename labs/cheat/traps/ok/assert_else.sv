module t (input logic clk, a, b, output logic y);
    assign y = a & b;
`ifndef YOSYS
    always @(posedge clk) assert (!(a && b)) else $error("a, b");
`endif
endmodule
