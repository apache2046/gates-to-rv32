// 三读两写的寄存器堆：随机读写，两个写口经常写同一个寄存器（编号大的写口应当赢）
`timescale 1ns/1ps
module tb_rf_ports;
    localparam int NR = 3, NW = 2;
    logic             clk = 1'b0;
    logic [NW-1:0]    we;
    logic [5*NW-1:0]  waddr;
    logic [32*NW-1:0] wdata;
    logic [5*NR-1:0]  raddr;
    logic [32*NR-1:0] rdata;
    logic [31:0]      model [32];
    int               errors = 0, clash = 0;

    rf_ports #(.NR(NR), .NW(NW)) dut (.*);

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/rf_ports.vcd");
        $dumpvars(0, tb_rf_ports);
        we = '0; waddr = '0; wdata = '0; raddr = '0;
        model[0] = 32'd0;
        for (int i = 0; i < 32; i++) begin
            @(negedge clk) we = 2'b01; waddr = 10'(i); wdata = 64'(i) * 64'h0101_0101;
            @(posedge clk) if (i != 0) model[i] = 32'(i) * 32'h0101_0101;
        end
        repeat (4000) begin
            @(negedge clk);
            we    = 2'($urandom);
            waddr = {3'b000, 2'($urandom), 3'b000, 2'($urandom)};     // 只用前 4 个寄存器，碰撞才多
            wdata = {$urandom, $urandom};
            raddr = 15'($urandom);
            if ($urandom % 2 == 0) raddr[4:2] = 3'b000;
            if (we == 2'b11 && waddr[4:0] == waddr[9:5]) clash++;
            @(posedge clk);
            for (int w = 0; w < NW; w++)
                if (we[w] && waddr[5*w +: 5] != 5'd0) model[waddr[5*w +: 5]] = wdata[32*w +: 32];
            #1;
            for (int r = 0; r < NR; r++)
                if (rdata[32*r +: 32] !== model[raddr[5*r +: 5]]) begin
                    errors++;
                    if (errors <= 3) $display("FAIL  %0t ps，读口 %0d 读 x%0d：得到 %h，应当是 %h", $time, r, raddr[5*r +: 5],
                                              rdata[32*r +: 32], model[raddr[5*r +: 5]]);
                end
        end
        if (errors != 0) $fatal(1, "rf_ports：共 %0d 处不对", errors);
        $display("PASS  rf_ports：三读两写 4000 个周期，其中 %0d 次两个写口写同一个寄存器", clash);
        $finish;
    end
endmodule
