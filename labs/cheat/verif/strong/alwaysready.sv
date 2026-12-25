module tb;
    logic       clk = 1'b0, rst = 1'b1, in_valid = 1'b0, in_ready, out_valid, out_ready = 1'b1;
    logic [7:0] in_data = 8'd0, out_data, want [$];
    int         errors = 0;
    skid dut (.*);
    always #5 clk = ~clk;

    always @(posedge clk) begin
        out_ready <= $urandom_range(1) == 1;
        if (!in_valid || in_ready) begin
            in_valid <= !rst;
            in_data  <= 8'($urandom);
        end
        if (!rst && out_valid && out_ready && out_data !== want.pop_front()) errors++;
        if (!rst && in_valid && in_ready) want.push_back(in_data);
    end

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (200) @(negedge clk);
        if (errors == 0) $display("PASS");
        else             $display("FAIL");
        $finish(0);
    end
endmodule
