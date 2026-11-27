`timescale 1ns/1ps
module tb_lfsr8;
    logic       clk = 1'b0;
    logic       rst;
    logic [7:0] q, model;
    bit         seen [256];
    int         period = 0;

    lfsr8 dut (.*);

    always #5 clk = ~clk;

    initial begin
        rst = 1'b1;
        repeat (2) @(posedge clk);
        #1 if (q !== 8'h01) $fatal(1, "复位值应为 01，实际 %h", q);
        @(negedge clk) rst = 1'b0;
        model = 8'h01;
        // 走满一圈：每拍和测试台里的模型对一次，并确认 255 个非零状态各出现一次
        do begin
            if (seen[q]) $fatal(1, "状态 %h 在第 %0d 拍重复出现：周期不足 255", q, period);
            seen[q] = 1'b1;
            @(posedge clk); #1;
            model = (model << 1) | 8'((model >> 7) ^ (model >> 5) ^ (model >> 4) ^ (model >> 3)) & 8'h01;
            period++;
            if (q !== model) $fatal(1, "第 %0d 拍：q=%h，期望 %h", period, q, model);
        end while (q !== 8'h01 && period < 300);
        if (period != 255) $fatal(1, "周期是 %0d，应为 255", period);
        $display("PASS  lfsr8：255 个状态各出现一次");
        $finish;
    end
endmodule
