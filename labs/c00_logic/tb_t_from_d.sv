`timescale 1ns/1ps
module tb_t_from_d;
    logic clk = 0, rst = 1, t = 0;
    logic q, want;
    int   errors = 0;

    t_from_d dut (.*);

    always #5 clk = ~clk;

    // 参考：直接照定义写
    always @(posedge clk) begin
        if (rst)    want <= 1'b0;
        else if (t) want <= ~want;
    end

    logic [0:15] tv = 16'b1101_0011_1010_0111;
    initial begin
        #12 rst = 0;
        for (int i = 0; i < 16; i++) begin
            @(negedge clk);
            if (q !== want) begin
                $display("FAIL t=%0t：q=%b，应为 %b", $time, q, want);
                errors++;
            end
            #1 t = tv[i];
        end
        if (errors != 0) $fatal(1, "t_from_d：%0d 处不符", errors);
        $display("PASS  t_from_d：t 为 1 时翻转，为 0 时保持");
        $finish;
    end
endmodule
