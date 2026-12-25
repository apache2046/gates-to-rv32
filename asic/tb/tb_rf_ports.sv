// 多口寄存器堆的测试台：四读两写，和一份模型比；两个写口经常写同一个寄存器，看编号大的是不是算数。
module tb_rf_ports;
    timeunit 1ns; timeprecision 1ps;
    localparam int R = 4, W = 2;

    logic               clk = 1'b0;
    logic [W-1:0]       we = '0;
    logic [W-1:0][4:0]  waddr = '0;
    logic [W-1:0][31:0] wdata = '0;
    logic [R-1:0][4:0]  raddr = '0;
    logic [R-1:0][31:0] rdata;
    logic [31:0]        model [32];
    int                 errors = 0, reads = 0, clash = 0;

    rf_ports #(.R (R), .W (W)) dut (.*);

    always #5 clk = ~clk;

    initial begin
        for (int i = 0; i < 32; i++) begin              // 先全部写一遍
            #1 we = 2'b01; waddr[0] = 5'(i); wdata[0] = $urandom; model[i] = wdata[0];
            @(posedge clk);
        end
        for (int n = 0; n < 5000; n++) begin
            #1 we = 2'($urandom);
            waddr[0] = 5'($urandom);
            waddr[1] = ($urandom_range(3) == 0) ? waddr[0] : 5'($urandom);
            for (int i = 0; i < W; i++) wdata[i] = $urandom;
            for (int i = 0; i < R; i++) raddr[i] = 5'($urandom);
            #3;
            for (int i = 0; i < R; i++) begin
                reads++;
                if (rdata[i] !== model[raddr[i]]) errors++;
            end
            if (we == 2'b11 && waddr[0] == waddr[1]) clash++;
            for (int i = 0; i < W; i++) if (we[i]) model[waddr[i]] = wdata[i];
            @(posedge clk);
        end
        if (errors == 0 && clash > 100) $display("PASS  %0d 个读出值全部正确；两个写口撞上同一个寄存器 %0d 次", reads, clash);
        else begin
            $display("FAIL  %0d 个读出值里有 %0d 个不对", reads, errors);
            $fatal(1);
        end
        $finish(0);
    end
endmodule
