// 练习 smul 的测试台：正负四种组合各数一遍，出错时先报哪一种组合错
`timescale 1ns/1ps
module tb_smul;
    localparam int N = 16;

    logic                  clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic signed [N-1:0]   a = '0, b = '0;
    logic signed [2*N-1:0] p;
    int                    cycles, bad [4], jobs = 0, kind;
    string                 names [4] = '{"正 × 正", "正 × 负", "负 × 正", "负 × 负"};

    smul #(.N(N)) dut (.clk, .rst, .start, .a, .b, .busy, .done, .p);

    always #5 clk = ~clk;

    task automatic mult(input int x, input int y);
        @(negedge clk);
        a = N'(x); b = N'(y); start = 1'b1;
        @(negedge clk);
        start = 1'b0; a = 'x; b = 'x;
        cycles = 1;
        while (!done && cycles < 40) begin
            @(negedge clk);
            cycles++;
        end
        jobs++;
        kind = 2 * int'(x < 0) + int'(y < 0);
        if (!done || int'(p) !== x * y) begin
            if (bad[kind] == 0) $display("  %s：%0d × %0d，得到 %0d，应当是 %0d", names[kind], x, y, p, x * y);
            bad[kind]++;
        end
    endtask

    initial begin
        for (int i = 0; i < 4; i++) bad[i] = 0;
        $dumpfile("build/smul.vcd");
        $dumpvars(0, tb_smul);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        mult(3, 5); mult(-3, 5); mult(3, -5); mult(-3, -5);
        mult(-32768, -32768); mult(-32768, 32767); mult(32767, -32768); mult(32767, 32767);
        mult(-1, -1); mult(0, -7); mult(-7, 0); mult(-32768, -1);
        for (int i = 0; i < 1000; i++) mult($signed(16'($urandom)), $signed(16'($urandom)));
        if (bad[0] + bad[1] + bad[2] + bad[3] != 0) begin
            $display("FAIL  smul：%0d 次里不对的有：正正 %0d，正负 %0d，负正 %0d，负负 %0d", jobs, bad[0], bad[1], bad[2], bad[3]);
            $fatal(1);
        end
        $display("PASS  smul：%0d 次乘法全对", jobs);
        $finish;
    end
endmodule
