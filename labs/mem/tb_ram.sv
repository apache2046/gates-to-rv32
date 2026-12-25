// 同一组激励同时加给两个 RAM：一个异步读，一个同步读
`timescale 1ns/1ps
module tb_ram;
    logic       clk = 1'b0;
    logic       we;
    logic [3:0] waddr, raddr;
    logic [7:0] wdata, rdata_async, rdata_sync;
    logic [7:0] model [16];          // 参考模型：测试台自己记的一份内容
    int         errors = 0;

    // .clk 是 .clk(clk) 的简写：端口和外面的信号同名时可以只写一遍
    ram_async #(.WIDTH(8), .DEPTH(16)) u_async (.clk, .we, .waddr, .wdata, .raddr, .rdata(rdata_async));
    ram_sync  #(.WIDTH(8), .DEPTH(16)) u_sync  (.clk, .we, .waddr, .wdata, .raddr, .rdata(rdata_sync));

    always #5 clk = ~clk;

    task automatic same(input string who, input logic [7:0] got, input logic [7:0] want);
        if (got !== want) begin
            errors++;
            if (errors <= 3) $display("FAIL  %0t ps，%s读地址 %0d：得到 %h，应当是 %h", $time, who, raddr, got, want);
        end
    endtask

    // 走一个周期：下降沿换输入，上升沿之后 1 ns 检查
    task automatic cyc(input logic w, input logic [3:0] wa, input logic [7:0] d, input logic [3:0] ra);
        logic [7:0] old;
        @(negedge clk);
        we = w; waddr = wa; wdata = d; raddr = ra;
        old = model[ra];
        #1 same("异步", rdata_async, old);              // 还没到时钟沿，异步读已经换成新地址的内容
        @(posedge clk);
        if (w) model[wa] = d;
        #1;
        same("异步", rdata_async, model[ra]);
        same("同步", rdata_sync, old);                  // 沿到来的那一刻，存储单元里还是旧内容
    endtask

    initial begin
        $dumpfile("build/ram.vcd");
        $dumpvars(0, tb_ram);
        we = 1'b0; waddr = '0; wdata = '0; raddr = 4'd3;
        cyc(1, 4'd3, 8'hA3, 4'd3);
        cyc(1, 4'd7, 8'hB7, 4'd3);
        cyc(1, 4'd9, 8'hC9, 4'd3);
        cyc(0, 4'd0, 8'h00, 4'd7);
        cyc(0, 4'd0, 8'h00, 4'd9);
        cyc(0, 4'd0, 8'h00, 4'd0);                      // 地址 0 从来没有写过：读出 x
        repeat (2000) cyc(1'($urandom), 4'($urandom), 8'($urandom), 4'($urandom));
        if (errors != 0) $fatal(1, "ram：共 %0d 处不对", errors);
        $display("PASS  ram：异步读、同步读各 2006 个周期，和参考模型一致");
        $finish;
    end
endmodule
