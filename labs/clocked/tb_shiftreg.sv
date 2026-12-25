// shiftreg 的测试台：两个移位寄存器对接，中间只有一根线 wire_bit。
// tx 装入一个字节，8 个周期之后，rx 里应当是同一个字节。先送一个固定的，再送 200 个随机的
`timescale 1ns/1ps
module tb_shiftreg;
    logic       clk = 1'b0;
    logic       rst, load, shift, wire_bit, unused_so;
    logic [7:0] byte_in, tx_q, rx_q;

    shiftreg tx (.clk(clk), .rst(rst), .load(load), .d(byte_in), .shift(shift), .si(1'b0),     .q(tx_q), .so(wire_bit));
    shiftreg rx (.clk(clk), .rst(rst), .load(1'b0), .d(8'h00),   .shift(shift), .si(wire_bit), .q(rx_q), .so(unused_so));

    always #5 clk = ~clk;

    task automatic send(input logic [7:0] b);
        load = 1'b1; byte_in = b; shift = 1'b0;
        @(negedge clk);
        load = 1'b0; shift = 1'b1;
        repeat (8) @(negedge clk);
        shift = 1'b0;
        if (rx_q !== b) begin
            $display("FAIL  shiftreg：%0t ns，送出 %b，收到 %b", $time, b, rx_q);
            $fatal(1, "串行线两头的字节不一样");
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/shiftreg.vcd");
        $dumpvars(0, tb_shiftreg);
        rst = 1'b1; load = 1'b0; shift = 1'b0; byte_in = 8'h00;
        @(negedge clk); rst = 1'b0;
        send(8'hB2);
        @(negedge clk);
        $dumpoff;
        repeat (200) send(8'($urandom));
        $display("PASS  shiftreg：201 个字节经过一根线，都原样到达");
        $finish;
    end
endmodule
