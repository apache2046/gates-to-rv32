// ram_2p：平时和同步读一样；读写撞在同一个单元时必须读出 x
`timescale 1ns/1ps
module tb_ram_2p;
    logic       clk = 1'b0;
    logic       we;
    logic [3:0] waddr, raddr;
    logic [7:0] wdata, rdata, want;
    logic [7:0] model [16];
    int         hits = 0;

    ram_2p #(.WIDTH(8), .DEPTH(16)) dut (.*);     // .* 把同名的端口和信号全部接上

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/ram_2p.vcd");
        $dumpvars(0, tb_ram_2p);
        we = 1'b0; waddr = '0; wdata = '0; raddr = '0;
        repeat (2000) begin
            @(negedge clk);
            we = 1'($urandom); waddr = 4'($urandom); wdata = 8'($urandom); raddr = 4'($urandom);
            want = (we && waddr == raddr) ? 8'hxx : model[raddr];
            if (we && waddr == raddr) hits++;
            @(posedge clk);
            if (we) model[waddr] = wdata;
            #1;
            if (rdata !== want) $fatal(1, "%0t ps：读地址 %0d 得到 %h，应当是 %h", $time, raddr, rdata, want);
        end
        $display("PASS  ram_2p：2000 个周期，其中 %0d 次读写撞在一起，读出的都是 x", hits);
        $finish;
    end
endmodule
