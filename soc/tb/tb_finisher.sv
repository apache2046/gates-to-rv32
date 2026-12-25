// finisher 的测试台：三种写法各自的结果；写错的、窄的写不算数；第一次说了算
`timescale 1ns/1ps
module tb_finisher;
    logic        clk = 1'b0, rst = 1'b1;
    logic        psel, penable, pwrite, pready, pslverr, halt, reboot;
    logic [31:0] paddr, pwdata, prdata, junk;
    logic [3:0]  pstrb;
    logic [15:0] code;
    always #5 clk = ~clk;
    apb_master m (.*);
    finisher dut (.*);

    task automatic check(input logic [31:0] v, input logic [17:0] want);
        rst = 1'b1; repeat (3) @(negedge clk); rst = 1'b0;
        m.wr(32'd4, v); m.wr8(32'd0, v[7:0]); m.wr(32'd0, 32'h1234_1234);
        m.transfer(32'd0, 1'b1, v, 4'b0011, junk);        // sh：数对了，可是只写半个字，也不算
        if (halt) $fatal(1, "FAIL  finisher：还没有真正写关机口，就停了");
        m.wr(32'd0, v); m.wr(32'd0, 32'h0099_3333);
        if ({halt, reboot, code} !== want) $fatal(1, "FAIL  finisher：写 %h 之后，halt = %b，reboot = %b，code = %0d", v, halt, reboot, code);
    endtask
    initial begin
        check(32'h0000_5555, {2'b10, 16'd0});
        check(32'h0000_7777, {2'b11, 16'd0});
        check(32'h0007_3333, {2'b10, 16'd7});
        check(32'h0000_3333, {2'b10, 16'd1});
        $display("PASS  finisher");
        $finish;
    end
endmodule
