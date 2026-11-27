// 三种安排的功能应当完全相同：同样的输入，每一拍的输出都一样，而且等于 fold(min(a, b) + c)，在第三个时钟沿之后出来。
`timescale 1ns/1ps
module tb_borrow;
    logic        clk = 1'b0;
    logic [31:0] a, b, c;
    logic [31:0] y_ff, y_rt, y_latch;

    pipe_ff    u_ff    (.clk, .a, .b, .c, .y (y_ff));
    pipe_rt    u_rt    (.clk, .a, .b, .c, .y (y_rt));
    pipe_latch u_latch (.clk, .a, .b, .c, .y (y_latch));

    always #5 clk = ~clk;

    function automatic logic [31:0] fold(input logic [31:0] x);
        fold = x ^ {x[15:0], x[31:16]};
    endfunction

    // 参考模型：算出期望值，放进一条三格的移位寄存器；这一拍进来的输入，要到第三个沿才从设计里出来
    logic [31:0] w0, w1, w2;
    int          n = 2000, errors = 0, checked = 0;

    initial begin
        void'($value$plusargs("n=%d", n));
        for (int i = 0; i < n; i++) begin
            @(negedge clk);
            a = $urandom;
            b = (i % 5 == 0) ? a + 32'd1 : $urandom;          // 时不时让 a、b 只差 1：比较要一直看到最低位
            c = (i % 7 == 0) ? 32'hFFFF_FFFF : $urandom;      // 时不时来一个会一路进位的数
            @(posedge clk);
            w2 = w1;
            w1 = w0;
            w0 = fold(((a < b) ? a : b) + c);
            #1;
            if (i >= 2) begin
                checked++;
                if (y_ff !== w2 || y_rt !== w2 || y_latch !== w2) begin
                    errors++;
                    if (errors <= 5)
                        $display("FAIL  第 %0d 拍：应为 %h，pipe_ff=%h pipe_rt=%h pipe_latch=%h", i, w2, y_ff, y_rt, y_latch);
                end
            end
        end
        if (errors != 0) $fatal(1, "FAIL  borrow：%0d 拍不一致", errors);
        $display("PASS  borrow：三种安排在 %0d 拍里输出完全相同", checked);
        $finish;
    end
endmodule
