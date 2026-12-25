module t;
    logic clk = 1'b0;
    logic [7:0] a [4], b [4];
    always @(posedge clk) for (int i = 0; i < 4; i++) b[i] <= a[i];
    initial begin
        for (int i = 0; i < 4; i++) a[i] = 8'(i);
        #1 clk = 1'b1;
        #1 if (b[3] === 8'd3) $display("PASS");
    end
endmodule
