// apb_ticket 的测试台：自己扮演 APB 的主设备，一个取号机不等待，一个每次等 2 个周期
`timescale 1ns/1ps
module tb_apb_ticket;
    logic        clk = 1'b0, rst = 1'b1;
    logic [1:0]  psel = 2'b00;
    logic        penable = 1'b0, pwrite = 1'b0;
    logic [31:0] paddr = 32'd0, pwdata = 32'd0;
    logic [3:0]  pstrb = 4'd0;
    logic [31:0] prdata, prdata0, prdata1;
    logic        pready, pslverr;
    logic [1:0]  ready2, err2;
    logic [4:0]  bad;
    int          cyc = 0;

    always #5 clk = ~clk;
    always @(posedge clk) cyc <= cyc + 1;

    apb_ticket #(.WAIT(0)) fast (.clk, .rst, .psel(psel[0]), .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata(prdata0), .pready(ready2[0]), .pslverr(err2[0]));
    apb_ticket #(.WAIT(2)) slow (.clk, .rst, .psel(psel[1]), .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata(prdata1), .pready(ready2[1]), .pslverr(err2[1]));
    assign prdata  = psel[1] ? prdata1 : prdata0;
    assign pready  = psel[1] ? ready2[1] : ready2[0];
    assign pslverr = psel[1] ? err2[1] : err2[0];

    apb_rules #(.NP(2)) rules (.clk, .rst, .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .pready(ready2), .bad);
    always @(posedge clk) if (!rst && bad !== 5'd0) $fatal(1, "FAIL  %0d ns，违反了 APB 的规矩：bad = %b", $time, bad);

    // 一次传输：SETUP 一个周期，ACCESS 直到 pready
    int          took;
    logic [31:0] got;
    logic        err;
    task automatic xfer(input int dev, input logic wr, input logic [31:0] addr, input logic [31:0] data, input logic [3:0] strb);
        int t0;
        t0 = cyc;
        psel = 2'(1 << dev); penable = 1'b0; pwrite = wr; paddr = addr; pwdata = data; pstrb = wr ? strb : 4'd0;
        @(negedge clk) penable = 1'b1;
        do @(posedge clk); while (!pready);
        got = prdata; err = pslverr;
        @(negedge clk) psel = 2'b00; penable = 1'b0;
        took = cyc - t0;
    endtask

    task automatic want(input logic [31:0] value, input logic e, input string what);
        if (got !== value || err !== e) $fatal(1, "FAIL  %s：读到 %0d（pslverr = %b），应当是 %0d（pslverr = %b）", what, got, err, value, e);
    endtask

    initial begin
        $dumpfile("build/apb_ticket.vcd");
        $dumpvars(0, tb_apb_ticket);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        xfer(0, 1'b1, 32'h0, 32'd40, 4'hf);                                 // 从 40 号开始
        xfer(0, 1'b0, 32'h0, 32'd0, 4'h0); want(40, 1'b0, "第一张");
        $display("不等待的取号机：一次传输 %0d 个周期", took);
        @(negedge clk);
        xfer(1, 1'b0, 32'h0, 32'd0, 4'h0); want(0, 1'b0, "慢取号机的第一张");
        $display("等 2 个周期的：   一次传输 %0d 个周期", took);
        for (int d = 0; d < 2; d++) begin
            for (int i = 1; i <= 5; i++) begin
                xfer(d, 1'b0, 32'h0, 32'd0, 4'h0); want((d == 0 ? 40 : 0) + i, 1'b0, "下一张");
            end
            xfer(d, 1'b0, 32'h4, 32'd0, 4'h0); want(6, 1'b0, "TAKEN");
            xfer(d, 1'b0, 32'h4, 32'd0, 4'h0); want(6, 1'b0, "再读一次 TAKEN");     // 读它没有副作用
        end
        xfer(0, 1'b1, 32'h0, 32'h0000_ab00, 4'b0010);                       // 只改第 1 个字节：46 = 0x2e → 0xab2e
        xfer(0, 1'b0, 32'h0, 32'd0, 4'h0); want(32'hab2e, 1'b0, "按字节写之后");
        xfer(0, 1'b0, 32'h8, 32'd0, 4'h0); want(0, 1'b1, "不存在的寄存器");
        $display("PASS  apb_ticket：每次读恰好发出一张号");
        $finish;
    end

    initial begin
        #20000;
        $fatal(1, "FAIL  apb_ticket：等太久了，pready 一直没有来");
    end
endmodule
