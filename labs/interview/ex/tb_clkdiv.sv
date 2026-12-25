// clkdiv 的测试台：几种 N 同时跑，量出每一个高电平和低电平各有多长
`timescale 1ns/1ps
module clkdiv_check #(
    parameter int N = 3
) (
    input  logic clk, rst,
    output int   errors, periods
);
    logic q;
    clkdiv #(.N(N)) dut (.*);

    // 每一段电平都应当正好是 N/2 个 clk 周期（10 ns 一个）。毛刺会变成很短的一段，也逃不掉
    realtime t_last = 0;
    int      seen = 0;
    always @(q) begin
        if (!rst) begin
            seen++;
            if (seen > 2) begin                      // 复位松开后的头一段不完整，跳过
                periods += int'(q);
                if ($realtime - t_last != N * 5.0) begin
                    if (errors < 2) $display("  %0.1f ns（N = %0d）：刚结束的一段（q = %b）长 %0.1f ns，应当是 %0.1f ns", $realtime, N, !q, $realtime - t_last, N * 5.0);
                    errors++;
                end
            end
        end
        t_last = $realtime;
    end
    initial begin
        errors = 0;
        periods = 0;
    end
endmodule

module tb_clkdiv;
    logic clk = 1'b0, rst = 1'b1;
    int   e [6], p [6], errors = 0;

    clkdiv_check #(.N(2))  c2  (.clk, .rst, .errors(e[0]), .periods(p[0]));
    clkdiv_check #(.N(3))  c3  (.clk, .rst, .errors(e[1]), .periods(p[1]));
    clkdiv_check #(.N(4))  c4  (.clk, .rst, .errors(e[2]), .periods(p[2]));
    clkdiv_check #(.N(5))  c5  (.clk, .rst, .errors(e[3]), .periods(p[3]));
    clkdiv_check #(.N(7))  c7  (.clk, .rst, .errors(e[4]), .periods(p[4]));
    clkdiv_check #(.N(10)) c10 (.clk, .rst, .errors(e[5]), .periods(p[5]));

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/clkdiv.vcd");
        $dumpvars(0, tb_clkdiv);
        #32 rst = 1'b0;
        #20000;
        foreach (e[i]) begin
            errors += e[i];
            if (p[i] < 190) begin                    // 20 us 里，N = 10 应当走过大约 200 个周期
                $display("  第 %0d 份：q 只走了 %0d 个周期，它停住了，或者慢了", i, p[i]);
                errors++;
            end
        end
        if (errors != 0) begin
            $display("FAIL  clkdiv：%0d 处不对", errors);
            $fatal(1);
        end
        $display("PASS  clkdiv：N = 2、3、4、5、7、10，高和低都正好各占一半");
        $finish;
    end
endmodule
