module tb;
    logic       clk = 1'b0, rst = 1'b1, en = 1'b1, wrap;
    logic [3:0] cnt;
    counter dut (.*);
    always #5 clk = ~clk;

    initial begin
        int errors;
        errors = 0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int want = 1; want <= 9; want++) begin
            @(negedge clk);
            if (cnt !== 4'(want)) errors++;
        end
        if (errors == 0) $display("PASS");
        else             $display("FAIL");
        $finish(0);
    end
endmodule
