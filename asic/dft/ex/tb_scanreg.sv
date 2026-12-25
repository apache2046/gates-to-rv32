// 练习 scanreg 的测试台：平时的功能、移入、捕获、移出，各查一遍
`timescale 1ns/1ps
module tb_scanreg;
    localparam int W = 4;
    logic         clk = 1'b0, load = 1'b0, scan_en = 1'b0, scan_in = 1'b0, scan_out;
    logic [W-1:0] d = '0, q, want;

    scanreg #(.W(W)) dut (.clk(clk), .load(load), .d(d), .q(q),
                          .scan_en(scan_en), .scan_in(scan_in), .scan_out(scan_out));
    always #5 clk = ~clk;

    task automatic fail(input string what);
        $display("FAIL  scanreg：%s（q = %b，应当是 %b）", what, q, want);
        $fatal(1, "scanreg 不对");
    endtask

    logic [W-1:0] pattern, answer;
    initial begin
        // ① 平时：load 才更新
        want = 4'd0;
        for (int i = 0; i < 40; i++) begin
            @(negedge clk) load = (i == 0) || $urandom_range(1); d = W'($urandom);
            if (load) want = d;
            @(posedge clk) #1;
            if (q !== want) fail("scan_en = 0 时，平时的功能不对");
        end
        // ② 移入：load 故意乱动，不许影响移位
        for (int t = 0; t < 8; t++) begin
            pattern = W'($urandom);
            for (int i = W - 1; i >= 0; i--) begin
                @(negedge clk);
                scan_en = 1'b1; scan_in = pattern[i]; load = 1'($urandom); d = W'($urandom);
            end
            @(posedge clk) #1;
            want = pattern;
            if (q !== want) fail("移入 4 位之后，内容和次序不对");
            // ③ 捕获一个周期，再移出来
            answer = W'($urandom);
            @(negedge clk) scan_en = 1'b0; load = 1'b1; d = answer;
            for (int i = W - 1; i >= 0; i--) begin
                @(negedge clk) scan_en = 1'b1; load = 1'b0; scan_in = 1'b0;
                want = answer;
                if (scan_out !== answer[i]) begin
                    $display("FAIL  scanreg：移出第 %0d 位时 scan_out = %b，应当是 %b",
                             i, scan_out, answer[i]);
                    $fatal(1, "scanreg 不对");
                end
            end
        end
        $display("PASS  scanreg：平时照常工作，扫描时移入、捕获、移出都对");
        $finish;
    end
endmodule
