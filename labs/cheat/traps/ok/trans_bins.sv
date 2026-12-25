module t;
    logic       clk = 1'b0;
    logic [1:0] v = 2'd0;
    always #5 clk = ~clk;
    covergroup cg @(posedge clk);
        coverpoint v { bins up = (2'd1 => 2'd2); bins down = (2'd2 => 2'd1); }
    endgroup
    cg c = new;
    initial begin
        @(negedge clk) v = 2'd1;
        @(negedge clk) v = 2'd2;                    // 只走过 1 → 2
        repeat (2) @(negedge clk);
        if (c.get_inst_coverage() == 50.0) $display("PASS"); else $display("FAIL");
        $finish;
    end
endmodule
