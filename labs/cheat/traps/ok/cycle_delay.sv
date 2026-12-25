module t;
    logic clk = 1'b0;
    int   q = 0;
    always #5 clk = ~clk;
    always @(posedge clk) q <= q + 1;
    default clocking cb @(posedge clk);
        input q;
    endclocking
    initial begin
        repeat (3) @(cb);
        if (cb.q == 2) $display("PASS"); else $display("FAIL");
        $finish;
    end
endmodule
