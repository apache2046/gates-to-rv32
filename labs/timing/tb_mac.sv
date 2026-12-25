// mac 的测试台，不管流水切了几段都能用：送进去的每一组，应当得到的结果先排进队列；
// out_valid 为 1 就从队头取一个来比。多一个、少一个、错一个都算错。顺便量出 latency。
// 前 10 个周期是手写的几组小数，出了错也把它们跑完，好在波形上看清楚；后面是随机的，出错就停
`timescale 1ns/1ps
module tb_mac;
    logic        clk = 1'b0;
    logic        rst, in_valid, out_valid;
    logic [15:0] a, b;
    logic [31:0] c, y;

    mac dut (.clk(clk), .rst(rst), .in_valid(in_valid), .a(a), .b(b), .c(c), .out_valid(out_valid), .y(y));

    always #5 clk = ~clk;

    logic [31:0] want [$];                        // 还没出来的结果，按送进去的次序
    int          when_in [$];                     // 它们各是在第几个沿之前送进去的
    int          edges = 0, got = 0, latency = 0;
    logic        failed = 1'b0;

    task automatic fail(input string why);        // 只报第一个错，后面的多半是它带出来的
        if (!failed) $display("FAIL  mac：%0t ns，out_valid=%b y=%0d：%s", $time, out_valid, y, why);
        failed = 1'b1;
    endtask

    always @(posedge clk) begin
        edges++;
        #1;
        if (!rst) begin
            if (out_valid === 1'bx) fail("out_valid 是不确定的值");
            if (out_valid) begin
                if (want.size() == 0)   fail("没有送进去这么多组，却多出来一个结果");
                else begin
                    if (y !== want[0])  fail($sformatf("应当是 %0d", want[0]));
                    latency = edges - when_in[0];
                    void'(want.pop_front());
                    void'(when_in.pop_front());
                    got++;
                end
            end
        end
    end

    task automatic send(input logic v, input logic [15:0] ta, input logic [15:0] tb, input logic [31:0] tc);
        in_valid = v; a = ta; b = tb; c = tc;
        if (v) begin
            want.push_back(32'(ta) * 32'(tb) + tc);
            when_in.push_back(edges);
        end
        @(negedge clk);
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/mac.vcd");
        $dumpvars(0, tb_mac);
        rst = 1'b1; in_valid = 1'b0; a = '0; b = '0; c = '0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        send(1'b1, 16'd3,  16'd5,  32'd1);        // 16
        send(1'b1, 16'd10, 16'd10, 32'd7);        // 107
        send(1'b0, 16'd9,  16'd9,  32'd9);        // 这个周期没有数据
        send(1'b1, 16'd2,  16'd9,  32'd4);        // 22
        repeat (6) send(1'b0, 16'd0, 16'd0, 32'd0);
        $dumpoff;
        for (int i = 0; i < 3000 && !failed; i++) send($urandom % 4 != 0, 16'($urandom), 16'($urandom), $urandom);
        repeat (8) send(1'b0, 16'd0, 16'd0, 32'd0);
        if (want.size() != 0) fail($sformatf("还有 %0d 个结果没有出来", want.size()));
        if (failed) $fatal(1);
        $display("PASS  mac：%0d 组都对，latency %0d 个周期", got, latency);
        $finish;
    end
endmodule
