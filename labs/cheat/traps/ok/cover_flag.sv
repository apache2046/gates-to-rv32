module t;
    logic clk = 1'b0;
    int   x = 0, hits = 0;
    always #5 clk = ~clk;
    always @(posedge clk) x <= x + 1;
    cover property (@(posedge clk) x == 5) hits++;
    initial begin
        repeat (10) @(posedge clk);
        #1 if (hits == 1) $display("PASS"); else $display("FAIL");
        $finish;
    end
endmodule
