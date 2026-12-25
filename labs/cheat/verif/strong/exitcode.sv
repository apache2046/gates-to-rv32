module tb;
    logic       clk = 1'b0, rst = 1'b1, en = 1'b1, wrap;
    logic [3:0] cnt;
    counter dut (.*);
    always #5 clk = ~clk;

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (10) @(negedge clk);
        if (cnt === 4'd0) $display("PASS");
        else              $fatal(1, "FAIL");
        $finish(0);
    end
endmodule
