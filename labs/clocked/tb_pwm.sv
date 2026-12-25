// pwm 的测试台：16 种 duty 全部试一遍，一圈 16 个周期里，out 为 1 的周期数应当正好等于 duty
`timescale 1ns/1ps
module tb_pwm;
    logic       clk = 1'b0;
    logic       rst, out;
    logic [3:0] duty;
    int         high;

    pwm #(.W(4)) dut (.clk(clk), .rst(rst), .duty(duty), .out(out));

    always #5 clk = ~clk;

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/pwm.vcd");
        $dumpvars(0, tb_pwm);
        for (int d = 0; d < 16; d++) begin
            rst = 1'b1; duty = 4'(d);                 // 每换一个 duty 都从头数起
            @(negedge clk); rst = 1'b0;
            high = 0;
            repeat (16) begin
                @(negedge clk);
                if (out) high++;
            end
            if (high != d || out === 1'bx) begin
                $display("FAIL  pwm：duty=%0d 时，16 个周期里有 %0d 个高电平", d, high);
                $fatal(1, "占空比不对");
            end
        end
        $display("PASS  pwm：duty 从 0 到 15，高电平的周期数都等于 duty");
        $finish;
    end
endmodule
