// decode 的测试台：写三个地方，读回来；再扫一遍各段的边界，确认每个地址恰好归一个人，或者没有人
`timescale 1ns/1ps
module tb_decode;
    logic        clk = 1'b0, rst = 1'b1, bad;
    logic [31:0] addr = 32'd0, wdata = 32'd0, rdata;
    logic [3:0]  wstrb = 4'd0;
    logic [7:0]  led;
    always #5 clk = ~clk;
    decode dut (.*);

    task automatic wr(input logic [31:0] a, input logic [31:0] d, input logic [3:0] s);
        @(negedge clk) addr = a; wdata = d; wstrb = s;
        @(negedge clk) wstrb = 4'd0;
    endtask
    task automatic rd(input logic [31:0] a, input logic [31:0] want, input logic none);
        addr = a; wstrb = 4'd0;
        #1;                                        // 当个周期就有结果
        if (rdata !== want || bad !== none) $fatal(1, "FAIL  读 0x%h：得到 %h，bad = %b；应当是 %h，%b", a, rdata, bad, want, none);
        @(negedge clk);
    endtask

    initial begin
        $dumpfile("build/decode.vcd");
        $dumpvars(0, tb_decode);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        wr(32'h0000_0000, 32'h1111_1111, 4'hf);
        wr(32'h0000_0ffc, 32'h2222_2222, 4'hf);
        wr(32'h1000_0000, 32'h0000_00a5, 4'h1);
        wr(32'h1000_0000, 32'h0000_9900, 4'h2);     // 只写第 1 个字节：LED 在第 0 个字节，不该变
        rd(32'h0000_0000, 32'h1111_1111, 1'b0);     // RAM 的第一个字没有被写 LED 的动作碰到
        rd(32'h0000_0ffc, 32'h2222_2222, 1'b0);
        rd(32'h1000_0000, 32'h0000_00a5, 1'b0);
        rd(32'h0000_1000, 32'd0, 1'b1);             // RAM 的后面一个字：没有人
        rd(32'h3000_0000, 32'd0, 1'b1);
        if (led !== 8'ha5) $fatal(1, "FAIL  led = %h", led);
        $display("PASS  decode：每个地址恰好归一个人，或者没有人");
        $finish;
    end
endmodule
