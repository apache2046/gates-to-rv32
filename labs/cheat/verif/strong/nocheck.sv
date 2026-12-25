module tb;
    logic       clk = 1'b0, rst = 1'b1, in_valid = 1'b0, out_valid;
    logic [7:0] in_data = 8'd0, out_data, want;
    int         errors = 0, checks = 0;
    stage dut (.*);
    always #5 clk = ~clk;

    always @(posedge clk) begin
        want <= in_data;
        if (!rst && out_valid) begin
            checks++;
            if (out_data !== want) errors++;
        end
    end

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (100) begin
            in_valid = 1'b1;
            in_data  = 8'($urandom);
            @(negedge clk);
        end
        if (errors == 0 && checks > 0) $display("PASS");
        else $display("FAIL");
        $finish(0);
    end
endmodule
