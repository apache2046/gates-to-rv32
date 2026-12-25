// 先把每个单元整字写一遍，再随机地按字节写、随机地读
`timescale 1ns/1ps
module tb_ram_be;
    logic        clk = 1'b0;
    logic [3:0]  wstrb, addr;
    logic [31:0] wdata, rdata, want = 32'hxxxx_xxxx;
    logic [31:0] model [16];
    int          errors = 0;

    ram_be #(.DEPTH(16)) dut (.*);

    always #5 clk = ~clk;

    task automatic cyc(input logic [3:0] s, input logic [3:0] a, input logic [31:0] d);
        @(negedge clk);
        wstrb = s; addr = a; wdata = d;
        if (s == 4'b0000) want = model[a];
        @(posedge clk);
        for (int b = 0; b < 4; b++) if (s[b]) model[a][8*b +: 8] = d[8*b +: 8];
        #1;
        if (rdata !== want) begin
            errors++;
            if (errors <= 3) $display("FAIL  %0t ps，单元 %0d：读出 %h，应当是 %h", $time, a, rdata, want);
        end
    endtask

    initial begin
        $dumpfile("build/ram_be.vcd");
        $dumpvars(0, tb_ram_be);
        wstrb = '0; addr = '0; wdata = '0;
        for (int i = 0; i < 16; i++) cyc(4'b1111, 4'(i), 32'h1111_1111 * i);
        cyc(4'b0010, 4'd3, 32'hAABB_CCDD);           // 只写第 1 个字节
        cyc(4'b0000, 4'd3, 32'h0000_0000);           // 应当读出 3333cc33
        repeat (3000) cyc(($urandom % 2 == 0) ? 4'b0000 : 4'($urandom), 4'($urandom), $urandom);
        if (errors != 0) $fatal(1, "ram_be：共 %0d 次读出不对", errors);
        $display("PASS  ram_be：3000 个周期，按字节写都对");
        $finish;
    end
endmodule
