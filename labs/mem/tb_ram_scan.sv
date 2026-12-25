// 在 RAM 里放好内容，让 ram_scan 求和，和测试台自己加出来的比。第一遍放 1 – 8，好认；之后放随机数
`timescale 1ns/1ps
module tb_ram_scan;
    localparam int DEPTH = 8;
    logic        clk = 1'b0;
    logic        rst, start, done, we;
    logic [2:0]  waddr, raddr;
    logic [7:0]  wdata, rdata;
    logic [15:0] sum, want;
    int          waited;

    ram_2p   #(.WIDTH(8), .DEPTH(DEPTH)) u_ram (.clk, .we, .waddr, .wdata, .raddr, .rdata);
    ram_scan #(.DEPTH(DEPTH))            dut   (.clk, .rst, .start, .raddr, .rdata, .done, .sum);

    always #5 clk = ~clk;

    task automatic round(input bit easy);
        want = '0;
        for (int i = 0; i < DEPTH; i++) begin
            we = 1'b1; waddr = 3'(i); wdata = easy ? 8'(i + 1) : 8'($urandom);
            want += 16'(wdata);
            @(negedge clk);
        end
        we = 1'b0; start = 1'b1;
        @(negedge clk) start = 1'b0;
        waited = 0;
        while (done !== 1'b1 && waited < 50) begin @(negedge clk); waited++; end
        if (done !== 1'b1) $fatal(1, "等了 50 个周期，done 一直没有来");
        if (sum !== want)  $fatal(1, "和是 %0d，应当是 %0d", sum, want);
        @(negedge clk);
    endtask

    initial begin
        $dumpfile("build/ram_scan.vcd");
        $dumpvars(0, tb_ram_scan);
        rst = 1'b1; start = 1'b0; we = 1'b0; waddr = '0; wdata = '0;
        @(negedge clk) rst = 1'b0;
        round(1'b1);
        repeat (200) round(1'b0);
        $display("PASS  ram_scan：201 遍求和都对");
        $finish;
    end
endmodule
