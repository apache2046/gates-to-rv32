// dice 的测试台：点数只能是 1 到 6；从按下按钮到点数开始变，正好隔着两级同步器
`timescale 1ns/1ps
module tb_dice;
    logic       clk = 1'b0;
    logic       rst, btn;
    logic [2:0] face;

    dice dut (.clk(clk), .rst(rst), .btn(btn), .face(face));

    always #5 clk = ~clk;

    // 参考：记住 btn 在前两个沿的取值，第三个沿才用上它
    logic h1 = 1'b0, h2 = 1'b0;
    int   want = 1;
    int   turns = 0;

    task automatic step(input logic b);
        btn = b;
        @(posedge clk); #1;
        if (h2) begin
            want = want % 6 + 1;
            turns++;
        end
        h2 = h1; h1 = b;
        if (face === 3'd0 || face === 3'd7 || $isunknown(face)) begin
            $display("FAIL  dice：%0t ns，骰子没有 %0d 点", $time, face);
            $fatal(1);
        end
        if (int'(face) != want) begin
            $display("FAIL  dice：%0t ns，点数是 %0d，应当是 %0d（按钮的变化要隔两级同步器才起作用）", $time, face, want);
            $fatal(1);
        end
        @(negedge clk);
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/dice.vcd");
        $dumpvars(0, tb_dice);
        rst = 1'b1; btn = 1'b0;
        repeat (3) @(negedge clk);
        if (face !== 3'd1) begin
            $display("FAIL  dice：复位之后点数是 %0d，应当是 1", face);
            $fatal(1);
        end
        rst = 1'b0;
        repeat (3)  step(1'b0);
        repeat (20) step(1'b1);          // 按住：转三圈多
        repeat (5)  step(1'b0);          // 松开：再走两步就停住
        repeat (400) step($urandom % 3 != 0);
        $display("PASS  dice：转了 %0d 步，点数始终在 1 到 6 之间", turns);
        $finish;
    end
endmodule
