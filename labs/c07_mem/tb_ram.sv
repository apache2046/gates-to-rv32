// 同一组激励同时加到两个 ram 上：一个异步读，一个同步读
`timescale 1ns/1ps
module tb_ram;
    logic       clk = 1'b0;
    logic       we;
    logic [3:0] waddr, raddr;
    logic [7:0] wdata, rdata_async, rdata_sync;

    ram #(.WIDTH(8), .DEPTH(16), .SYNC_READ(1'b0)) u_async (.clk, .we, .waddr, .wdata, .raddr, .rdata(rdata_async));
    ram #(.WIDTH(8), .DEPTH(16), .SYNC_READ(1'b1)) u_sync  (.clk, .we, .waddr, .wdata, .raddr, .rdata(rdata_sync));

    always #5 clk = ~clk;

    task automatic write(input logic [3:0] a, input logic [7:0] d);
        @(negedge clk) we = 1'b1; waddr = a; wdata = d;
        @(negedge clk) we = 1'b0;
    endtask

    initial begin
        $dumpfile("build/ram.vcd");
        $dumpvars(0, tb_ram);
        we = 1'b0; waddr = '0; wdata = '0; raddr = '0;
        write(4'd3, 8'hA3);
        write(4'd7, 8'hB7);
        write(4'd9, 8'hC9);
        // 换读地址：异步读当拍就变，同步读要等下一个上升沿
        @(negedge clk) raddr = 4'd3;
        #1 if (rdata_async !== 8'hA3) $fatal(1, "异步读应当立刻给出 A3");
        @(posedge clk); #1;
        if (rdata_sync !== 8'hA3) $fatal(1, "同步读应当在下一拍给出 A3");
        @(negedge clk) raddr = 4'd7;
        #1 if (rdata_async !== 8'hB7 || rdata_sync !== 8'hA3) $fatal(1, "换地址后：异步变、同步还没变");
        @(posedge clk); #1;
        if (rdata_sync !== 8'hB7) $fatal(1, "同步读晚一拍");
        @(negedge clk) raddr = 4'd9;
        @(posedge clk); #1;
        if (rdata_async !== 8'hC9 || rdata_sync !== 8'hC9) $fatal(1, "两者最终一致");
        // 没写过的单元是 x
        @(negedge clk) raddr = 4'd0;
        #1 if (rdata_async !== 8'hxx) $fatal(1, "没写过的单元应当是 x");
        @(negedge clk);
        $display("PASS  ram");
        $finish;
    end
endmodule
