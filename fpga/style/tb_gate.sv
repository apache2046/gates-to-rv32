// 门级仿真：左边是 RTL，右边是综合出来的网表（SB_LUT4、SB_RAM40_4K、SB_MAC16……），同样的输入，每个周期都要一样。
`timescale 1ns/1ps
module tb_gate;
    logic        clk = 1'b0, rst = 1'b1, rtl, gate;
    logic [15:0] step = 16'd0;
    logic [7:0]  volume = 8'd0;
    int          bad = 0, ones = 0;

    tone      u_rtl  (.clk, .rst, .step, .volume, .audio(rtl));
    tone_gate u_gate (.clk, .rst, .step, .volume, .audio(gate));

    always #5 clk = ~clk;

    initial begin
        repeat (4) @(negedge clk);
        rst = 1'b0;
        repeat (6) @(negedge clk);                      // 流水线里原来的内容先走完
        for (int i = 0; i < 100000; i++) begin
            if (i % 5000 == 0) begin                    // 换一个音高，换一个音量
                step   = 16'($urandom);
                volume = 8'($urandom);
            end
            @(posedge clk);
            #1;
            if (gate !== rtl) begin
                bad++;
                if (bad == 1) $display("第 %0d 个周期：RTL %b，网表 %b", i, rtl, gate);
            end
            ones += int'(rtl);
            @(negedge clk);
        end
        if (bad != 0) $display("FAIL  gate：100000 个周期里有 %0d 个不一样", bad);
        else          $display("PASS  gate：100000 个周期处处相同，其中 %0d 个周期输出 1", ones);
        $finish;
    end
endmodule
