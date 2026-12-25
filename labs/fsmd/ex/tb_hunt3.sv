// 找错之三的测试台。第一遍：每个字节之间空两位。第二遍：一个紧接一个。发送方的时钟都快千分之五。
// 第三遍：还是一个紧接一个，发送方快 3%。只修了一半的，过得了前两遍，过不了这一遍。
`timescale 1ns/1ps
module tb_hunt3;
    localparam int  CPB = 16;
    real LEN = 10.0 * CPB / 1.005;                  // 对方的一位有多长（ns）

    logic       clk = 1'b0, rst = 1'b1, line = 1'b1;
    logic       valid, frame_err, overrun;
    logic [7:0] data, sent;
    logic [7:0] want [$];
    int         got = 0, bad = 0, errs = 0, count = 0;

    hunt3 #(.CLKS_PER_BIT(CPB)) dut (.clk, .rst, .rx(line), .valid, .data, .ready(1'b1), .frame_err, .overrun);

    always #5 clk = ~clk;

    always @(posedge clk) begin
        if (frame_err) errs++;
        if (valid) begin
            got++;
            if (want.size() == 0 || data !== want[0]) begin
                if (bad == 0 && want.size() != 0)
                    $display("  前 %0d 个字节全对；第 %0d 个收到 %h，应当是 %h（%0t ns）", got - 1, got, data, want[0], $time);
                bad++;
            end
            if (want.size() != 0) void'(want.pop_front());
        end
    end

    task automatic put(input logic [7:0] v, input real gap);
        want.push_back(v);
        count++;
        line = 1'b0; #(LEN);
        for (int i = 0; i < 8; i++) begin
            line = v[i]; #(LEN);
        end
        line = 1'b1; #(LEN);
        if (gap > 0.0) #(gap);
    endtask

    task automatic verdict(input string what);
        #(30.0 * CPB);
        if (bad != 0 || errs != 0 || got != count) begin
            $display("FAIL  hunt3（%s）：发了 %0d 个字节，收到 %0d 个，其中 %0d 个不对，帧错误 %0d 次", what, count, got, bad, errs);
            $fatal(1);
        end
        $display("  %s：%0d 个字节全对", what, count);
        got = 0; count = 0;
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/hunt3.vcd");
        $dumpvars(0, tb_hunt3);
        repeat (3) @(negedge clk);
        rst = 1'b0;
        #(30.0 * CPB);
        for (int i = 0; i < 100; i++) put(8'($urandom), 2.0 * LEN);
        verdict("慢慢发");
        for (int i = 0; i < 100; i++) put(8'($urandom), 0.0);
        verdict("连着发");
        LEN = 10.0 * CPB / 1.03;
        for (int i = 0; i < 100; i++) put(8'($urandom), 0.0);
        verdict("连着发，对方快 3%");
        $display("PASS  hunt3");
        $finish;
    end
endmodule
