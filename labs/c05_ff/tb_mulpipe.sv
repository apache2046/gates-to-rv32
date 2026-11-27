// 每一拍送进一组新的随机数，两个乘法器同时算。mulreg 的结果晚 2 拍出来，mulpipe 晚 3 拍。
`timescale 1ns/1ps
module tb_mulpipe;
    logic        clk = 1'b0;
    logic [15:0] a = '0, b = '0;
    logic [31:0] p1, p2;

    mulreg  u1 (.clk, .a, .b, .p(p1));
    mulpipe u2 (.clk, .a, .b, .p(p2));

    always #5 clk = ~clk;

    int unsigned rng = 32'h1357_9BDF;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    // 参考：把每一拍送进去的积记下来，过 2 拍、3 拍再拿出来比
    logic [31:0] want [4];
    int n = 0, checked = 0, errors = 0;
    always @(posedge clk) begin
        want[3] <= want[2];
        want[2] <= want[1];
        want[1] <= want[0];
        want[0] <= 32'(a) * 32'(b);
        n <= n + 1;
        if (n >= 4) begin
            checked++;
            if (p1 !== want[1]) errors++;       // 输入寄存器一拍 + 乘法一拍
            if (p2 !== want[2]) errors++;       // 再多一拍
        end
    end

    initial begin
        if ($test$plusargs("wave")) begin
            $dumpfile("build/mulpipe.vcd");
            $dumpvars(0, tb_mulpipe);
        end
        repeat (2000) begin
            @(negedge clk);
            a = 16'(rnd());
            b = 16'(rnd());
        end
        @(negedge clk);
        $display("连续 %0d 拍，每拍一组新的输入：两个乘法器每拍各出一个结果，mulreg 晚 2 拍，mulpipe 晚 3 拍", checked);
        if (errors != 0) $fatal(1, "tb_mulpipe：%0d 个结果不对", errors);
        $display("PASS  mulpipe");
        $finish;
    end
endmodule
