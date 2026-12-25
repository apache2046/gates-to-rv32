// s2p 的测试台：同一串位同时送给 W = 8 和 W = 5 两份设计，各自和参考模型逐周期核对。
// 输入在下降沿改；输出是寄存器，在下降沿看，离上升沿正好半个周期
`timescale 1ns/1ps
module s2p_check #(
    parameter int W = 8
) (
    input  logic clk, rst, bit_valid, bit_in,
    output int   errors, words
);
    logic         word_valid;
    logic [W-1:0] word;
    s2p #(.W(W)) dut (.*);

    // 参考模型：把收到的位一位一位接到 acc 后面，数到 W 就是一个字
    logic [W-1:0] acc = '0, want = '0;
    int           n = 0;
    bit           want_valid = 1'b0, seen = 1'b0;
    always @(posedge clk) begin
        want_valid = 1'b0;
        if (rst) begin
            n = 0;
            seen = 1'b0;                 // 复位之后，word 的内容不作要求，等下一个字
        end else if (bit_valid) begin
            acc = W'({acc, bit_in});
            n++;
            if (n == W) begin
                n = 0;
                want = acc;
                want_valid = 1'b1;
                seen = 1'b1;
                words++;
            end
        end
    end

    always @(negedge clk) if (!rst) begin
        if (word_valid !== want_valid) begin
            if (errors < 3) $display("  %0t ns（W = %0d）：word_valid = %b，应当是 %b", $time, W, word_valid, want_valid);
            errors++;
        end else if (seen && word !== want) begin
            if (errors < 3 && want_valid)       $display("  %0t ns（W = %0d）：word = %b，应当是 %b", $time, W, word, want);
            else if (errors < 3) $display("  %0t ns（W = %0d）：word 变成了 %b，应当保持 %b，直到下一个字收满", $time, W, word, want);
            errors++;
        end
    end

    initial begin
        errors = 0;
        words  = 0;
    end
endmodule

module tb_s2p;
    logic clk = 1'b0, rst = 1'b1, bit_valid = 1'b0, bit_in = 1'b0;
    int   e8, e5, n8, n5, gap;

    s2p_check #(.W(8)) c8 (.clk, .rst, .bit_valid, .bit_in, .errors(e8), .words(n8));
    s2p_check #(.W(5)) c5 (.clk, .rst, .bit_valid, .bit_in, .errors(e5), .words(n5));

    always #5 clk = ~clk;

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/s2p.vcd");
        $dumpvars(0, tb_s2p);
        repeat (2) @(negedge clk);
        rst <= 1'b0;
        for (int i = 0; i < 3000; i++) begin
            // 每 500 个周期换一种忙闲：一直有位、偶尔有空闲、大多数时候空闲
            gap = (i / 500) % 3 * 40;
            bit_valid <= ($urandom_range(99) >= gap);
            bit_in    <= 1'($urandom);
            rst       <= (i % 700 == 333);       // 半路上复位：收了一半的字要丢掉
            @(negedge clk);
        end
        bit_valid <= 1'b0;
        repeat (3) @(negedge clk);
        if (e8 + e5 != 0) begin
            $display("FAIL  s2p：%0d 个周期不对", e8 + e5);
            $fatal(1);
        end
        $display("PASS  s2p：W = 8 收了 %0d 个字，W = 5 收了 %0d 个字", n8, n5);
        $finish;
    end
endmodule
