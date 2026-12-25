// button 的测试台：按 5 次。每次按下和松开的头几十纳秒里，触点随机地通断几次，然后才稳定。
// 两次按键之间再加一串短促的干扰，每次只有 4 个周期宽：它们不该被当成按键
`timescale 1ns/1ps
module tb_button;
    logic clk = 1'b0, rst = 1'b1, btn_raw = 1'b0, btn, press, press_naive;

    button #(.STABLE(16)) dut (.clk(clk), .rst(rst), .btn_raw(btn_raw), .btn(btn), .press(press), .press_naive(press_naive));

    always #5 clk = ~clk;

    // 自己写一个伪随机数发生器：种子固定，每次运行、换哪个仿真器都是同一串
    int unsigned rng = 32'h7A31_C0DE;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    // 抖动：随机翻几次，最后停在 level
    task automatic bounce(input logic level);
        for (int k = 0; k < 6; k++) begin
            btn_raw = ~btn_raw;
            #(1.0 + 0.001 * (rnd() % 9000));
        end
        btn_raw = level;
    endtask

    int n_press = 0, n_naive = 0;
    always @(posedge clk) if (!rst) begin
        if (press)       n_press++;
        if (press_naive) n_naive++;
    end

    initial begin
        $dumpfile("build/button.vcd");
        $dumpvars(0, tb_button);
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 5; i++) begin
            #(300.0 + 0.001 * (rnd() % 7000));
            bounce(1'b1);           // 按下
            #(400.0 + 0.001 * (rnd() % 7000));
            bounce(1'b0);           // 松开
        end
        $display("按了 5 次。不消抖直接取上升沿：数出 %0d 次；消抖之后：数出 %0d 次", n_naive, n_press);
        #400;
        repeat (8) begin            // 干扰：高 4 个周期、低 4 个周期，来回 8 次
            btn_raw = 1'b1; #40;
            btn_raw = 1'b0; #40;
        end
        #400;
        if (n_press != 5) begin
            $display("FAIL  button：加上一串短干扰之后，数出 %0d 次，应当还是 5 次", n_press);
            $fatal(1, "次数不对");
        end
        $display("PASS  button：5 次按键正好 5 个脉冲，短干扰没有被当成按键");
        $finish;
    end
endmodule
