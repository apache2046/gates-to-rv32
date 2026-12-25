// 用 $sin 直接算出应当是多少，和电路从表里读出来的比
`timescale 1ns/1ps
module tb_sine;
    logic       clk = 1'b0;
    logic       rst;
    logic [7:0] step, sample;
    logic [7:0] phase = 8'd0;       // 测试台自己记的相位
    int         want, errors = 0;

    sine dut (.*);

    always #5 clk = ~clk;

    function automatic int ideal(input logic [7:0] p);
        ideal = $rtoi(127.5 + 127.5 * $sin(6.283185307179586 * p / 256.0) + 0.5);
    endfunction

    initial begin
        $dumpfile("build/sine.vcd");
        $dumpvars(0, tb_sine);
        rst = 1'b1; step = 8'd1;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 1500; i++) begin
            if (i == 300) step = 8'd4;           // 走快四倍，频率就高四倍
            if (i == 600) step = 8'd37;
            want = ideal(phase);
            @(posedge clk);
            phase = phase + step;
            #1;
            if (sample !== 8'(want)) begin
                errors++;
                if (errors <= 3) $display("FAIL  第 %0d 个周期（step = %0d）：sample = %0d，应当是 %0d", i, step, sample, want);
            end
            @(negedge clk);
        end
        if (errors != 0) $fatal(1, "sine：共 %0d 个周期不对", errors);
        $display("PASS  sine：1500 个采样，三种频率，都和 $sin 算出来的一致");
        $finish;
    end
endmodule
