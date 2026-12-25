// fan 的测试台：4 位输入只有 16 种，全部试一遍，然后从头再试一遍
// 标准答案是照着需求手填的 16 行表，没有照抄设计里的 if 和 case
`timescale 1ns/1ps
module tb_fan;
    logic       open, hot, beep, lamp;
    logic [1:0] mode, speed;
    int         bad = 0;

    fan dut (.open(open), .mode(mode), .hot(hot), .speed(speed), .beep(beep), .lamp(lamp));

    // 下标是 {open, mode, hot}，内容是 {speed, beep, lamp}
    localparam logic [3:0] WANT [16] = '{
        4'b00_0_0, 4'b00_0_0,    // 盖着，关
        4'b01_0_1, 4'b01_0_1,    // 盖着，低速
        4'b10_0_1, 4'b10_0_1,    // 盖着，高速
        4'b01_0_1, 4'b10_0_1,    // 盖着，自动：不热低速，热就高速
        4'b00_1_0, 4'b00_1_0, 4'b00_1_0, 4'b00_1_0,    // 盖子开着：一律停转、鸣叫
        4'b00_1_0, 4'b00_1_0, 4'b00_1_0, 4'b00_1_0};

    task automatic check(input logic [3:0] v);
        logic [1:0] want_speed;
        logic       want_beep, want_lamp;
        {open, mode, hot} = v;
        {want_speed, want_beep, want_lamp} = WANT[v];
        #10;
        if (speed !== want_speed || beep !== want_beep || lamp !== want_lamp) begin
            if (bad < 2 || bad == 8)
                $display("  %0t ns：open=%b mode=%0d hot=%b，speed=%0d beep=%b lamp=%b，应当是 speed=%0d beep=%b lamp=%b",
                         $time, open, mode, hot, speed, beep, lamp, want_speed, want_beep, want_lamp);
            bad++;
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/fan.vcd");
        $dumpvars(0, tb_fan);
        for (int i = 0; i < 16; i++) check(i[3:0]);
        for (int i = 0; i < 16; i++) check(i[3:0]);    // 第二遍：看看开过盖子之后会不会留下什么
        if (bad != 0) begin
            $display("FAIL  fan：32 次检查里有 %0d 次不对", bad);
            $fatal(1);
        end
        $display("PASS  fan：16 种输入，前后试了两遍，全部正确");
        $finish;
    end
endmodule
