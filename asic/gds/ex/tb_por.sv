// 练习 por 的测试台：在随便什么时刻按下、放开复位引脚，看 rst 守不守规矩
`timescale 1ns/1ps
module tb_por;
    logic clk = 1'b0, rst_pin_n = 1'b1, rst, run = 1'b0;
    por dut (.clk, .rst_pin_n, .rst);

    always #5 if (run) clk = !clk;                  // run = 0：时钟还没有起来

    realtime edge_at = 0;                           // 上一个时钟上升沿的时刻
    always @(posedge clk) edge_at = $realtime;

    task automatic fail(input string why);
        $display("FAIL  por：%s（%.1f ns）", why, $realtime);
        $finish;
        #1;
    endtask

    int      n;
    realtime off;
    initial begin
        // 刚上电：时钟还没有起来，引脚拉低就要复位
        #3 rst_pin_n = 1'b0;
        #1 if (rst !== 1'b1) fail("时钟还没有起来的时候，引脚拉低了，rst 却不是 1");
        #20 run = 1'b1;
        for (int k = 0; k < 60; k++) begin
            #(30 + $urandom_range(0, 99) / 10.0) rst_pin_n = 1'b1;       // 随便什么时刻放开
            off = $realtime;
            n = 0;
            while (rst !== 1'b0 && n < 80) #1 n++;
            if (n == 80) fail("引脚放开以后，rst 一直没有放开");
            if ($realtime - edge_at > 1.01) fail("rst 在两个时钟沿中间放开了：有的触发器这个周期醒，有的下个周期才醒");
            if ($realtime - off < 10.0) fail("rst 放开得太急，引脚放开以后不到一个周期：第一级触发器可能还没有稳定");
            #(40 + $urandom_range(0, 99) / 10.0) rst_pin_n = 1'b0;       // 随便什么时刻按下
            #1 if (rst !== 1'b1) fail("引脚拉低以后，rst 没有马上变成 1");
        end
        // 很短的一按：引脚只低 2 ns，多半落在两个时钟沿中间。rst 照样要按规矩来，至少盖住一个完整的周期
        rst_pin_n = 1'b1;
        for (int k = 0; k < 20; k++) begin
            #(60 + $urandom_range(0, 99) / 10.0) rst_pin_n = 1'b0;
            #2 rst_pin_n = 1'b1;
            off = $realtime;
            n = 0;
            while (rst !== 1'b0 && n < 80) #1 n++;
            if ($realtime - off < 10.0) fail("引脚只低了 2 ns，rst 也只跟着低了一小截：很短的一按，复位就不完整");
        end
        $display("  60 次放开、60 次按下，时刻随机，都对");
        $display("PASS  时序");
        $finish;
    end
endmodule
