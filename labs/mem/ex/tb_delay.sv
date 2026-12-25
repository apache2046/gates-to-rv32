// 对几种 n 各跑 300 个周期，和测试台里记下的历史比；不对时告诉你实际延迟了几个周期
`timescale 1ns/1ps
module tb_delay;
    localparam int DEPTH = 64;
    logic       clk = 1'b0;
    logic       rst;
    logic [6:0] n;
    logic [7:0] din, dout;
    logic [7:0] hist [1024];                 // 每个周期送进去的数
    int         k, errors, found;

    delay #(.WIDTH(8), .DEPTH(DEPTH)) dut (.*);

    always #5 clk = ~clk;

    task automatic try_n(input int want);
        n = 7'(want); rst = 1'b1; din = 8'h00;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        errors = 0; found = -1;
        for (k = 0; k < 300; k++) begin
            din = 8'($urandom);
            hist[k] = din;
            @(posedge clk);
            #1;
            // 第 k 个沿之后，n 级触发器的输出应当是第 k − (n − 1) 个数
            if (k >= DEPTH + 8 && dout !== hist[k - (want - 1)]) begin
                errors++;
                if (found < 0) for (int d = 1; d < DEPTH + 8; d++) if (dout === hist[k - (d - 1)] && found < 0) found = d;
            end
            @(negedge clk);
        end
        if (errors != 0) begin
            if (found > 0) $display("FAIL  n = %0d：实际延迟了 %0d 个周期", want, found);
            else           $display("FAIL  n = %0d：输出和最近的历史都对不上", want);
            $fatal(1, "delay：n = %0d 时 %0d 个周期不对", want, errors);
        end
    endtask

    initial begin
        $dumpfile("build/delay.vcd");
        $dumpvars(0, tb_delay);
        try_n(2); try_n(3); try_n(7); try_n(33); try_n(63); try_n(64);
        $display("PASS  delay：n = 2、3、7、33、63、64 都对");
        $finish;
    end
endmodule
