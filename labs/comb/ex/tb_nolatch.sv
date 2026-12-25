// nolatch 的测试台：16 种输入，按两种不同的次序各试一遍。有锁存器的话，次序一变结果就会变
`timescale 1ns/1ps
module tb_nolatch;
    logic [1:0] phase;
    logic       night, blink, red, yellow, green;
    int         bad = 0;

    nolatch dut (.phase(phase), .night(night), .blink(blink), .red(red), .yellow(yellow), .green(green));

    // 平时四个相位各亮哪几盏：{红, 黄, 绿}
    localparam logic [2:0] DAY [4] = '{3'b100, 3'b110, 3'b001, 3'b010};

    task automatic check(input logic [3:0] v);
        logic [2:0] want;
        {night, blink, phase} = v;
        want = night ? {1'b0, blink, 1'b0} : DAY[phase];
        #10;
        if ({red, yellow, green} !== want) begin
            if (bad < 5)
                $display("  night=%b blink=%b phase=%0d：红黄绿=%b%b%b，应当是 %b",
                         night, blink, phase, red, yellow, green, want);
            bad++;
        end
    endtask

    initial begin
        for (int i = 0; i < 16; i++) check(i[3:0]);
        for (int i = 0; i < 16; i++) check({i[1:0], i[3:2]});
        if (bad != 0) begin
            $display("FAIL  nolatch：32 次检查里有 %0d 次不对", bad);
            $fatal(1);
        end
        $display("PASS  nolatch：功能正确");
        $finish;
    end
endmodule
