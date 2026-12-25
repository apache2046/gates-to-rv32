// 找错之二的测试台。第一遍：接收的一方一直有空，还要量一量中间有没有空周期。第二遍：两头都时有时无。
`timescale 1ns/1ps
module tb_hunt2;
    logic       clk = 1'b0, rst = 1'b1, in_valid = 1'b0, in_ready, out_valid, out_ready = 1'b0;
    logic [7:0] in_data = 8'd0;
    logic [3:0] out_data;
    int         sent = 0, got = 0, bubbles = 0, n, phase = 1;
    logic [3:0] want [$];
    logic       taken;

    hunt2 dut (.clk, .rst, .in_valid, .in_data, .in_ready, .out_valid, .out_data, .out_ready);

    always #5 clk = ~clk;

    task automatic fail(input string why);
        $display("FAIL  hunt2（第 %0d 遍）：%s", phase, why);
        $fatal(1);
    endtask

    // 每个时钟沿：看这一沿上交了什么
    always @(posedge clk) if (!rst) begin
        if (out_valid && out_ready) begin
            if (want.size() == 0) fail("多送了一个半字节");
            if (out_data !== want[0])
                fail($sformatf("第 %0d 个半字节收到 %h，应当是 %h", got + 1, out_data, want[0]));
            void'(want.pop_front());
            got++;
        end else if (phase == 1 && got > 0 && got < 2 * n) begin
            bubbles++;
        end
        if (in_valid && in_ready) begin
            want.push_back(in_data[7:4]);
            want.push_back(in_data[3:0]);
            sent++;
        end
    end

    task automatic run(input int count, input logic calm);
        n = count; sent = 0; got = 0;
        taken = 1'b1;
        while (sent < n) begin
            @(negedge clk);
            if (taken) begin
                in_valid = calm || ($urandom_range(0, 2) != 0);
                in_data  = in_valid ? 8'($urandom) : 'x;
            end
            out_ready = calm || ($urandom_range(0, 1) == 0);
            #1 taken  = !in_valid || in_ready;      // 没有交出去的字节，下个周期要原样举着
        end
        @(negedge clk) in_valid = 1'b0;
        for (int i = 0; i < 40 && got < 2 * n; i++) begin
            @(negedge clk);
            out_ready = calm || ($urandom_range(0, 1) == 0);
        end
        @(negedge clk);
        if (got != 2 * n) fail($sformatf("送进去 %0d 个字节，只出来 %0d 个半字节", n, got));
    endtask

    initial begin
        $dumpfile("build/hunt2.vcd");
        $dumpvars(0, tb_hunt2);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        run(300, 1'b1);
        if (bubbles != 0) fail($sformatf("接收的一方一直有空，中间却空了 %0d 个周期", bubbles));
        $display("  第 1 遍：接收的一方一直有空，300 个字节全对，中间没有空周期");
        phase = 2;
        run(300, 1'b0);
        $display("PASS  hunt2：两遍都对");
        $finish;
    end
endmodule
