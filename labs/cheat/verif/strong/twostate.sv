module tb;
    logic       clk = 1'b0, rst = 1'b1, en = 1'b1, wrap;
    logic [3:0] cnt;
    counter dut (.*);
    always #5 clk = ~clk;

    initial begin
        logic [3:0] got;
        repeat (2) @(negedge clk);
        got = cnt;
        if (got === 0) $display("PASS");
        else           $display("FAIL");
        $finish(0);
    end
endmodule
