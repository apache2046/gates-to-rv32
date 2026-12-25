module tb_halfcycle;
    logic        clk = 1'b0;
    logic [8:0]  a = 9'd0;
    logic [15:0] offset = 16'd0, y, want [4];
    int          bad2 = 0, bad3 = 0;
    halfcycle dut (.*);
    always #5 clk = ~clk;
    function automatic logic [15:0] f(input int i, input logic [15:0] off);
        return 16'((i * i * 13 + i * 7) ^ (i << 5)) + off;
    endfunction
    initial begin
        for (int n = 0; n < 3000; n++) begin
            @(negedge clk);
            if (n > 8) begin
                if (y !== want[1]) bad2++;      // 隔两个上升沿
                if (y !== want[2]) bad3++;      // 隔三个上升沿
            end
            want[3] = want[2];
            want[2] = want[1];
            want[1] = want[0];
            #1;
            a       = 9'($urandom);
            offset  = 16'($urandom);
            want[0] = f(int'(a), offset);
        end
        if (bad2 == 0)      $display("功能正确，latency 两个周期");
        else if (bad3 == 0) $display("功能正确，latency 三个周期");
        else                $display("FAIL  隔 2 个或 3 个上升沿，结果都不对");
        $finish;
    end
endmodule
