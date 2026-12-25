// mbus_axi 的测试台：mbus 主设备 → 转接头 → AXI4 内存。两边的口都有人盯着规矩
`timescale 1ns/1ps
module tb_mbus_axi;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    mbus_pkg::req_t req;
    mbus_pkg::rsp_t rsp;
    logic        awvalid, awready, wvalid, wready, wlast, bvalid, bready, arvalid, arready, rvalid, rready, rlast;
    logic [31:0] awaddr, wdata, araddr, rdata;
    logic [7:0]  awlen, arlen;
    logic [2:0]  awsize, arsize;
    logic [1:0]  awburst, arburst, bresp, rresp, bid, rid;
    logic [3:0]  wstrb;

    mbus_master #(.NAME("m"), .SEED(4)) m (.clk, .rst, .req, .rsp);
    mbus_watch  #(.NAME("m"))           w (.clk, .rst, .req, .rsp);
    mbus_axi dut (.*);
    axi_mem   #(.WORDS(1024), .LAT(3)) mem (.*, .awid(2'd0), .arid(2'd0));
    axi_watch                          aw  (.*, .awid(2'd0), .arid(2'd0));

    initial begin
        $dumpfile("build/mbus_axi.vcd");
        $dumpvars(0, tb_mbus_axi);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 4; i++) begin m.wbuf[i] = 32'h0000_00a0 + i; m.sbuf[i] = 4'hf; end
        m.write(32'h20, 4);
        m.read(32'h20, 4);
        for (int i = 0; i < 4; i++)
            if (m.rbuf[i] !== 32'h0000_00a0 + i) $fatal(1, "FAIL  读回来的第 %0d 个字是 %h", i, m.rbuf[i]);
        m.stall = 40; m.messy = 1'b1; m.win[0] = 32'h400; m.hole = 32'h8000_0000;
        m.traffic(300);
        $display("PASS  mbus_axi：%0d 次访问，两边的规矩都没有违反，数据全部对得上", m.count);
        $finish;
    end

    initial begin
        #1_000_000;
        $fatal(1, "FAIL  mbus_axi：等太久了，有一次访问没有走完");
    end
endmodule
