module tb_st;
    logic       clk = 1'b0, rst = 1'b1, en = 1'b1;
    logic [3:0] q;

    counter dut (.clk(clk), .rst(rst), .en(en), .q(q));

    initial repeat (10) #5 clk = ~clk;

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (5) @(negedge clk);
        $display("q = %0d", q);
        $finish(0);
    end
endmodule
