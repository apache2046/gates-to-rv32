// mul2 的测试台：随机的操作数，随机的空闲，结果和参考值逐个比对
`timescale 1ns/1ps
module tb_mul2;
    logic        clk = 1'b0, rst = 1'b1, in_valid = 1'b0, in_ready, out_valid;
    logic [15:0] a = '0, b = '0;
    logic [31:0] p;

    mul2 dut (.*);
    always #5 clk = ~clk;

    logic [31:0] want [$];
    int          sent = 0, got = 0, bad = 0;

    always @(posedge clk) begin
        if (!rst && in_valid && in_ready) begin
            want.push_back(32'(a) * 32'(b));
            sent++;
        end
        if (!rst && out_valid) begin
            if (want.size() == 0 || p !== want[0]) begin
                bad++;
                if (bad <= 3) $display("%0t ns：p = %0d，应当是 %0d", $time / 1000, p, want.size() == 0 ? 32'd0 : want[0]);
            end
            void'(want.pop_front());
            got++;
        end
    end

    initial begin
        if ($test$plusargs("vcd")) begin
            $dumpfile("build/mul2.vcd");
            $dumpvars(0, tb_mul2);
        end
        repeat (2) @(negedge clk);
        rst = 1'b0;
        while (sent < 1000) begin
            in_valid = ($urandom % 4) != 0;
            a = 16'($urandom);
            b = 16'($urandom);
            @(negedge clk);
        end
        in_valid = 1'b0;
        repeat (6) @(negedge clk);
        if (bad != 0 || got != sent) $fatal(1, "FAIL  mul2：送进 %0d 组，出来 %0d 组，错 %0d 组", sent, got, bad);
        $display("PASS  mul2：%0d 组全对", got);
        $finish;
    end
endmodule
