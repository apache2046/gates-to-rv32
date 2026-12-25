// axi_reader 的测试台。
//   平时：各种起始地址和长度，下游随机不收，核对每一个字；再故意跨几次 4 KB 边界
//   +bench：下游永远收得下，读 512 个字，只量用了多少个周期（扫描用，参数在编译时给）
`timescale 1ns/1ps
module tb_axi_reader #(
    parameter int MAXB = 16,
    parameter int OUT  = 4,
    parameter int LAT  = 20
);
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    logic        start = 1'b0, busy, ready = 1'b0, valid, error;
    logic [31:0] addr = 32'd0, data;
    logic [15:0] words = 16'd0;
    logic        arvalid, arready, rvalid, rready, rlast;
    logic [31:0] araddr, rdata;
    logic [7:0]  arlen;
    logic [2:0]  arsize;
    logic [1:0]  arburst, rresp, rid;

    axi_reader #(.MAXB(MAXB), .OUT(OUT)) dut (.*);

    // 写通道没有人用
    logic awready, wready, bvalid;
    logic [1:0] bid, bresp;
    axi_mem #(.WORDS(4096), .LAT(LAT), .DEPTH(8)) mem (
        .*, .awvalid(1'b0), .awid(2'd0), .awaddr(32'd0), .awlen(8'd0), .awsize(3'd0), .awburst(2'd0),
        .wvalid(1'b0), .wdata(32'd0), .wstrb(4'd0), .wlast(1'b0), .bready(1'b1), .arid(2'd0)
    );
    axi_watch watch (
        .*, .awvalid(1'b0), .awid(2'd0), .awaddr(32'd0), .awlen(8'd0), .awsize(3'd0), .awburst(2'd0),
        .wvalid(1'b0), .wdata(32'd0), .wstrb(4'd0), .wlast(1'b0), .bready(1'b1), .arid(2'd0)
    );

    int seed = 1, stall = 0, cyc = 0, bursts = 0;
    always @(posedge clk) begin
        cyc <= cyc + 1;
        if (arvalid && arready) bursts <= bursts + 1;
    end

    int t0, took;
    task automatic run(input logic [31:0] a, input int n);
        int got;
        @(negedge clk) start = 1'b1; addr = a; words = 16'(n);
        t0 = cyc;
        @(negedge clk) start = 1'b0;
        got = 0;
        while (got < n) begin
            ready = int'($unsigned($random(seed)) % 100) >= stall;
            @(posedge clk);
            if (valid && ready) begin
                if (data !== 32'hc000_0000 + a / 4 + got) $fatal(1, "FAIL  axi_reader：从 0x%h 读 %0d 个字，第 %0d 个是 %h", a, n, got, data);
                got++;
            end
            @(negedge clk);
        end
        took = cyc - t0;
        ready = 1'b0;
        repeat (3) @(negedge clk);
        if (busy || valid) $fatal(1, "FAIL  axi_reader：读完了却没有停下");
    endtask

    int b0;
    initial begin
        for (int i = 0; i < 4096; i++) mem.mem[i] = 32'hc000_0000 + i;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        if ($test$plusargs("bench")) begin
            run(32'h0, 512);
            $display("MAXB=%0d OUT=%0d LAT=%0d cycles=%0d", MAXB, OUT, LAT, took);
            $finish;
        end
        $dumpfile("build/axi_reader.vcd");
        $dumpvars(0, tb_axi_reader);
        b0 = bursts;
        run(32'h0ff0, 12);                                          // 从 4 KB 边界前 4 个字的地方开始读 12 个字
        $display("从 0x0ff0 读 12 个字：拆成 %0d 次 burst", bursts - b0);
        if (bursts - b0 != 2) $fatal(1, "FAIL  axi_reader：应当在 4 KB 边界上拆成 2 次");
        stall = 40;
        for (int k = 0; k < 60; k++) run(32'(($unsigned($random(seed)) % 3000) * 4), 1 + int'($unsigned($random(seed)) % 200));
        $display("PASS  axi_reader：%0d 次 burst，每个字都对，没有一次跨过 4 KB 边界", bursts);
        $finish;
    end

    initial begin
        #5_000_000;
        $fatal(1, "FAIL  axi_reader：等太久了");
    end
endmodule
