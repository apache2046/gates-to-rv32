module tb;
    logic       clk = 1'b0, rst = 1'b1, in_valid = 1'b0, in_ready, out_valid, out_ready = 1'b1;
    logic [7:0] in_data = 8'd0, out_data, want [$];
    int         errors = 0, n = 0;
    hs_reg dut (.*);
    always #5 clk = ~clk;

    always @(posedge clk) if (!rst) begin
        if (out_valid && out_ready) begin
            n++;
            if (out_data !== want.pop_front()) errors++;
        end
        if (in_valid && in_ready) want.push_back(in_data);
    end

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (20) begin
            in_valid = 1'b1;
            in_data  = 8'($urandom);
            @(negedge clk);
        end
        in_valid = 1'b0;
        repeat (10) @(negedge clk);
        if (errors == 0 && n > 0 && want.size() == 0)
            $display("PASS");
        else
            $display("FAIL");
        $finish(0);
    end
endmodule
