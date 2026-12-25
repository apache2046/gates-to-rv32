// 五种典型的共享方式，各要用几次总线。每一种都从空的 cache 开始；MESI=0、1 各编译一遍来比。
`timescale 1ns/1ps
`ifndef MESI
`define MESI 0
`endif
module tb_traffic;
    localparam int AW = 8, LINES = 4, WORDS = 4, LA = AW - $clog2(WORDS);
    logic               clk = 1'b0, rst;
    logic [1:0]         req, we, ready;
    logic [1:0][AW-1:0] addr;
    logic [1:0][31:0]   wdata, rdata;
    logic               bus_busy, bus_who;
    logic [1:0]         bus_kind;
    logic [LA-1:0]      bus_line;
    two_cores #(.AW(AW), .LINES(LINES), .WORDS(WORDS), .MESI(1'(`MESI))) dut (.*);
    always #5 clk = ~clk;

    int kinds [4];
    always @(posedge clk) if (rst === 1'b0 && bus_busy) kinds[bus_kind]++;

    task automatic access(input int k, input bit w, input int at, input logic [31:0] d, output logic [31:0] q);
        @(negedge clk) req[k] = 1'b1;
        we[k]    = w;
        addr[k]  = AW'(at);
        wdata[k] = d;
        @(posedge clk);
        while (!ready[k]) @(posedge clk);
        q = rdata[k];
        @(negedge clk) req[k] = 1'b0;
    endtask
    logic [31:0] v;
    task automatic look(input int k, input int at);     // 读一次
        access(k, 1'b0, at, '0, v);
    endtask
    task automatic bump(input int k, input int at);     // 加 1：读一次，写一次
        access(k, 1'b0, at, '0, v);
        access(k, 1'b1, at, v + 1, v);
    endtask
    task automatic begin_case();
        @(negedge clk) rst = 1'b1;
        req = '0;
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 4; i++) kinds[i] = 0;
    endtask
    task automatic end_case(input string name, input int n);
        $display("  %-4s  %s：读写 %0d 次，总线 %0d 次（读 %0d，读并独占 %0d，只要作废 %0d，写回 %0d）", `MESI ? "MESI" : "MSI",
                 name, n, kinds[0] + kinds[1] + kinds[2] + kinds[3], kinds[0], kinds[1], kinds[2], kinds[3]);
    endtask

    initial begin
        for (int i = 0; i < 2 ** LA; i++) dut.mem[i] = '0;
        req = '0; we = '0; addr = '0; wdata = '0; rst = 1'b1;
        repeat (2) @(negedge clk);
        begin_case();
        for (int i = 0; i < 64; i++) begin bump(0, i); bump(1, 128 + i); end
        end_case("各改各的一片", 256);
        begin_case();
        for (int n = 0; n < 10; n++) for (int i = 0; i < 16; i++) begin look(0, i); look(1, i); end
        end_case("都只读同一片", 320);
        begin_case();
        for (int n = 0; n < 64; n++) begin bump(0, 0); bump(1, 0); end
        end_case("抢同一个计数器", 256);
        begin_case();
        for (int n = 0; n < 64; n++) begin bump(0, 0); bump(1, 1); end
        end_case("各一个计数器，在同一行", 256);
        begin_case();
        for (int n = 0; n < 64; n++) begin bump(0, 0); bump(1, 4); end
        end_case("各一个计数器，在两行", 256);
        $finish(0);
    end
endmodule
