// 每个周期送进一组新的数，两个乘法器同时算。
// mulreg 的结果隔 2 个上升沿出来，mulpipe 隔 3 个；两个都是每个周期出一个结果
`timescale 1ns/1ps
module tb_mulpipe;
    logic        clk = 1'b0;
    logic [15:0] a = '0, b = '0;
    logic [31:0] p1, p2;

    mulreg  u1 (.clk(clk), .a(a), .b(b), .p(p1));
    mulpipe u2 (.clk(clk), .a(a), .b(b), .p(p2));

    always #5 clk = ~clk;

    // 参考：每个沿把送进去的积记下来，过几个沿再拿出来比
    logic [31:0] want [4];
    int n = 0, checked = 0, errors = 0;
    always @(posedge clk) begin
        #1;                                        // 沿之后 1 ns，输出已经换成新值
        want[3] = want[2]; want[2] = want[1]; want[1] = want[0];
        want[0] = 32'(a) * 32'(b);
        n++;
        if (n > 4) begin
            checked++;
            if (p1 !== want[1]) errors++;          // 又过了 1 个沿：一共 2 个
            if (p2 !== want[2]) errors++;          // 又过了 2 个沿：一共 3 个
        end
    end

    initial begin
        $dumpfile("build/mulpipe.vcd");
        $dumpvars(0, tb_mulpipe);
        // 前几组用小一点的数，波形上看得懂
        @(negedge clk); a = 16'd3;   b = 16'd5;
        @(negedge clk); a = 16'd10;  b = 16'd12;
        @(negedge clk); a = 16'd7;   b = 16'd300;
        @(negedge clk); a = 16'd200; b = 16'd600;
        @(negedge clk); a = 16'd25;  b = 16'd4;
        @(negedge clk); a = 16'd0;   b = 16'd0;
        repeat (4) @(negedge clk);
        $dumpoff;
        repeat (2000) begin
            @(negedge clk); a = 16'($urandom); b = 16'($urandom);
            if ($urandom % 8 == 0) a = 16'($urandom % 2);          // 光靠随机很难碰到 0 和 1，
            if ($urandom % 8 == 0) b = 16'hFFFF;                   // 也很难碰到最大的数，单独多送几次
        end
        @(negedge clk);
        $display("连续核对 %0d 个周期，每个周期一组新的输入：mulreg 隔 2 个沿出结果，mulpipe 隔 3 个", checked);
        if (errors != 0) begin
            $display("FAIL  mulpipe：%0d 个结果不对", errors);
            $fatal(1);
        end
        $display("PASS  mulpipe");
        $finish;
    end
endmodule
