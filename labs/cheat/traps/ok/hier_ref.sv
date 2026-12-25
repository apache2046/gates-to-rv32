module sub (input logic clk, output logic q, output logic [3:0] cnt);
    always_ff @(posedge clk) cnt <= cnt + 4'd1;
    assign q = cnt[3];
endmodule
module t (input logic clk, output logic q, output logic [3:0] y);
    sub u (.clk, .q, .cnt(y));
endmodule
