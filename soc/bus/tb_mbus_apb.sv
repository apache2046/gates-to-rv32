// mbus_apb 的测试台：左边一个 mbus 主设备，右边三个 APB 外设：两台取号机（不等待、等 2 个周期）和一块随机等待的寄存器组
`timescale 1ns/1ps
module tb_mbus_apb;
    localparam int NP = 3;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    mbus_pkg::req_t req;
    mbus_pkg::rsp_t rsp;
    logic [NP-1:0]       psel, pready, pslverr;
    logic                penable, pwrite;
    logic [31:0]         paddr, pwdata;
    logic [3:0]          pstrb;
    logic [NP-1:0][31:0] prdata;
    logic [4:0]          bad;

    mbus_master #(.NAME("m"), .SEED(3)) m (.clk, .rst, .req, .rsp);
    mbus_watch  #(.NAME("m"))           w (.clk, .rst, .req, .rsp);
    mbus_apb #(
        .NP(NP),
        .BASE({32'h1000_2000, 32'h1000_1000, 32'h1000_0000}),
        .MASK({32'hffff_f000, 32'hffff_f000, 32'hffff_f000})
    ) dut (.clk, .rst, .req, .rsp, .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata, .pready, .pslverr);

    apb_ticket #(.WAIT(0)) p0 (.clk, .rst, .psel(psel[0]), .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata(prdata[0]), .pready(pready[0]), .pslverr(pslverr[0]));
    apb_ticket #(.WAIT(2)) p1 (.clk, .rst, .psel(psel[1]), .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata(prdata[1]), .pready(pready[1]), .pslverr(pslverr[1]));
    apb_mem                p2 (.clk, .rst, .psel(psel[2]), .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata(prdata[2]), .pready(pready[2]), .pslverr(pslverr[2]));

    apb_rules #(.NP(NP)) rules (.clk, .rst, .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .pready, .bad);
    always @(posedge clk) if (!rst && bad !== 5'd0) $fatal(1, "FAIL  %0d ns，桥违反了 APB 的规矩：bad = %b", $time, bad);

    initial begin
        $dumpfile("build/mbus_apb.vcd");
        $dumpvars(0, tb_mbus_apb);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        m.wbuf[0] = 32'd40; m.sbuf[0] = 4'hf;
        m.write(32'h1000_1000, 1);                                         // 慢取号机从 40 号开始
        $display("写慢取号机：请求到响应 %0d 个周期", m.t_last - m.t_req);
        m.read(32'h1000_1000, 1);
        $display("读慢取号机：拿到 %0d 号，%0d 个周期", m.rbuf[0], m.t_last - m.t_req);
        if (m.rbuf[0] !== 32'd40) $fatal(1, "FAIL  第一张应当是 40 号");
        m.read(32'h1000_0000, 1);
        $display("读快取号机：拿到 %0d 号，%0d 个周期", m.rbuf[0], m.t_last - m.t_req);
        if (m.rbuf[0] !== 32'd0) $fatal(1, "FAIL  第一张应当是 0 号");
        m.read(32'h1000_0004, 1);
        if (m.rbuf[0] !== 32'd1) $fatal(1, "FAIL  只读过一次，TAKEN = %0d", m.rbuf[0]);

        // 随机停顿之下，每次读也必须恰好拿走一张
        m.stall = 40; m.messy = 1'b1;
        for (int i = 1; i <= 50; i++) begin
            m.read(32'h1000_1000, 1);
            if (m.rbuf[0] !== 32'd40 + i) $fatal(1, "FAIL  第 %0d 次读拿到 %0d 号，应当是 %0d 号", i, m.rbuf[0], 40 + i);
        end
        m.read(32'h1000_1004, 1);
        if (m.rbuf[0] !== 32'd51) $fatal(1, "FAIL  一共应当发出 51 张，TAKEN = %0d", m.rbuf[0]);
        m.read(32'h1000_1008, 1);
        if (m.errs != 1) $fatal(1, "FAIL  外设说 pslverr，桥没有转成 r_err");
        m.fill(4, 1'b0);
        m.write(32'h1000_20f0, 4);                                         // 4 拍的写，全部合法
        if (m.errs != 0) $fatal(1, "FAIL  合法的 4 拍写报了错");
        m.win[0] = 32'h1000_2000; m.hole = 32'h1000_3000;                  // burst 被拆成一次次的传输
        m.traffic(300);
        $display("PASS  mbus_apb：%0d 次访问，数据、错误、次数全部对得上", m.count);
        $finish;
    end

    initial begin
        #5_000_000;
        $fatal(1, "FAIL  mbus_apb：等太久了，有一次访问没有走完");
    end
endmodule
