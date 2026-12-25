module tb_histogram;
    logic        clk = 1'b0, rst, ready, valid = 1'b0;
    logic [7:0]  pixel = 8'd0, raddr = 8'd0;
    logic [15:0] count;
    int          want [256];
    int          n;
    histogram dut (.*);
    always #5 clk = ~clk;

    initial begin
        for (int round = 0; round < 3; round++) begin
            @(negedge clk) rst = 1'b1;                          // 第二、三轮：上一轮的计数必须清掉
            repeat (2) @(negedge clk);
            rst = 1'b0;
            for (int i = 0; i < 256; i++) want[i] = 0;
            #1;
            for (n = 0; ready !== 1'b1 && n < 1000; n++) @(negedge clk);
            if (ready !== 1'b1) begin
                $display("FAIL  等了 1000 个周期，ready 还没有变成 1");
                $fatal(1);
            end
            for (int i = 0; i < 6000; i++) begin
                valid = ($urandom_range(9) != 0);
                // 一半的时候亮度不变，其余在很窄或很宽的范围里跳
                if ($urandom_range(1) == 0) pixel = ($urandom_range(1) == 0) ? 8'($urandom) : 8'(100 + $urandom_range(3));
                if (valid) want[pixel]++;
                @(negedge clk);
            end
            valid = 1'b0;
            repeat (4) @(negedge clk);
            for (int i = 0; i < 256; i++) begin
                raddr = 8'(i);
                @(negedge clk);
                if (count !== 16'(want[i])) begin
                    $display("FAIL  第 %0d 轮，亮度 %0d 应当有 %0d 个，得到 %0d 个", round + 1, i, want[i], count);
                    $fatal(1);
                end
            end
        end
        $display("功能正确：三轮，每轮 6000 个周期");
        $finish;
    end
endmodule
