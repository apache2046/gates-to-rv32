// 两路数据固定是 a0 和 0b，来回切换 500 次。clk_b 域每个周期选出来的，只应该是这两个数之一。
`timescale 1ns/1ps
module tb_sel_cross;
    logic       clk_a = 1'b0, clk_b = 1'b0, rst_a = 1'b1, swap = 1'b0;
    logic [7:0] d0 = 8'ha0, d1 = 8'h0b, y;
    logic [1:0] sel_a, sel_b;

    sel_cross #(.W(8)) dut (.clk_a, .rst_a, .swap, .sel_a, .clk_b, .d0, .d1, .sel_b, .y);

    always #5.0  clk_a = ~clk_a;
    always #3.65 clk_b = ~clk_b;

    localparam int N = 500;
    int bad = 0;
    bit on  = 1'b0;
    always @(posedge clk_b) begin
        #0.5;
        if (on && y !== d0 && y !== d1) begin
            bad++;
            if (bad <= 3) $display("  %0.1f ns：sel_b = %b，选出来的是 %h", $realtime, sel_b, y);
            if (bad == 1) begin
                #40 $dumpoff;
            end
        end
    end

    initial begin
        cdc_sim::init();
        $dumpfile("build/sel_cross.vcd");
        $dumpvars(0, tb_sel_cross);
        repeat (3) @(negedge clk_a);
        rst_a = 1'b0;
        repeat (6) @(posedge clk_b);
        on = 1'b1;
        for (int i = 0; i < N; i++) begin
            repeat (6) @(negedge clk_a);
            swap = 1'b1;
            @(negedge clk_a) swap = 1'b0;
        end
        #60;
        $display("切换 %0d 次，clk_b 域选错 %0d 个周期", N, bad);
        if (bad != 0) begin
            $display("FAIL  sel_cross：两根选择线没有同时到");
            $fatal(1, "sel_b 出现了 00 或 11");
        end
        $display("PASS  sel_cross");
        $finish;
    end
endmodule
