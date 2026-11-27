// 按 5 次按键。每次按下和松开的头 40 ns 里，触点会随机地通断几次（抖动），然后才稳定。
`timescale 1ns/1ps
module tb_button;
    logic clk = 1'b0, rst = 1'b1, btn_raw = 1'b0, btn, press, press_naive;

    button #(.STABLE(16)) dut (.*);

    always #5 clk = ~clk;

    int unsigned rng = 32'h7A31_C0DE;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    // 抖动：在 40 ns 里随机翻几次，最后停在 level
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
        if ($test$plusargs("wave")) begin
            $dumpfile("build/button.vcd");
            $dumpvars(0, tb_button);
        end
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 5; i++) begin
            #(300.0 + 0.001 * (rnd() % 7000));
            bounce(1'b1);           // 按下
            #(400.0 + 0.001 * (rnd() % 7000));
            bounce(1'b0);           // 松开
        end
        #400;
        $display("按了 5 次。不消抖直接取上升沿：数出 %0d 次；消抖之后：数出 %0d 次", n_naive, n_press);
        if (n_press != 5) $fatal(1, "tb_button：消抖之后应当正好 5 次");
        $display("PASS  button");
        $finish;
    end
endmodule
