// 练习 axi_writer 的测试台：各种起始地址和长度，数据口随机断流；内存里该变的都变了，不该变的一个没动。
// 然后换一个挑剔的从设备：看到 wvalid 才肯收地址（规范允许）。最后写一段没有内存的地址，看 error
`timescale 1ns/1ps
module tb_axi_writer;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    logic        start = 1'b0, busy, error, valid = 1'b0, ready;
    logic [31:0] addr = 32'd0, data = 32'd0;
    logic [15:0] words = 16'd0;
    logic        awvalid, awready, wvalid, wready, wlast, bvalid, bready;
    logic [31:0] awaddr, wdata;
    logic [7:0]  awlen;
    logic [2:0]  awsize;
    logic [1:0]  awburst, bresp, bid;
    logic [3:0]  wstrb;
    axi_writer #(.MAXB(16)) dut (.*);

    logic        arready, rvalid, rlast;
    logic [31:0] rdata;
    logic [1:0]  rresp, rid;
    logic        picky = 1'b0, take_aw, mem_awready;         // 挑剔的时候，两样都看到了才收地址
    assign take_aw = !picky || wvalid;
    assign awready = mem_awready && take_aw;
    axi_mem #(.WORDS(4096)) mem (.*, .awvalid(awvalid && take_aw), .awready(mem_awready), .awid(2'd0), .arvalid(1'b0), .arid(2'd0), .araddr(32'd0), .arlen(8'd0), .arsize(3'd0), .arburst(2'd0), .rready(1'b1));
    axi_watch watch             (.*, .awid(2'd0), .arvalid(1'b0), .arid(2'd0), .araddr(32'd0), .arlen(8'd0), .arsize(3'd0), .arburst(2'd0), .rready(1'b1));

    int seed = 1, stall = 0, bursts = 0, waiting = 0;
    logic [31:0] book [0:4095];
    always @(posedge clk) if (!rst) begin
        if (awvalid && awready) begin bursts <= bursts + 1; waiting <= waiting + 1; end
        if (bvalid && bready) waiting <= waiting - 1 + int'(awvalid && awready);
    end

    int stuck = 0;
    always @(posedge clk) begin
        stuck = (picky && awvalid && !wvalid && valid) ? stuck + 1 : 0;
        if (stuck == 100) $fatal(1, "FAIL  axi_writer：awvalid 举了 100 个周期，数据也早就有了，wvalid 却没有举。这个从设备看到 wvalid 才收地址，你在等 awready 才送数据，两边都等下去了");
    end

    task automatic run(input logic [31:0] a, input int n);
        int b0, least, left, at, k;
        logic [31:0] here;
        b0 = bursts;
        @(negedge clk) start = 1'b1; addr = a; words = 16'(n);
        @(negedge clk) start = 1'b0;
        if (busy !== 1'b1) $fatal(1, "FAIL  axi_writer：start 之后 busy 应当是 1");
        for (int i = 0; i < n; i++) begin
            while (int'($unsigned($random(seed)) % 100) < stall) @(negedge clk);
            valid = 1'b1; data = $random(seed);
            here = a + 32'(4 * i);
            if (!here[31]) book[here[13:2]] = data;       // 最高位是 1 的地址后面没有内存
            do @(posedge clk); while (!ready);
            @(negedge clk) valid = 1'b0;
        end
        while (busy) @(negedge clk);
        if (waiting != 0) $fatal(1, "FAIL  axi_writer：busy 已经放下，却还有 %0d 次写响应没有回来", waiting);
        for (int i = 0; i < 4096; i++)
            if (mem.mem[i] !== book[i]) $fatal(1, "FAIL  axi_writer：从 0x%h 写 %0d 个字之后，内存里第 %0d 个字是 %h，应当是 %h", a, n, i, mem.mem[i], book[i]);
        least = 0; left = n; at = int'(a[11:2]);          // 至少要拆成几次
        while (left > 0) begin
            k = (left > 16) ? 16 : left;
            if (k > 1024 - at) k = 1024 - at;
            left = left - k; at = (at + k) % 1024; least = least + 1;
        end
        if (bursts - b0 != least) $fatal(1, "FAIL  axi_writer：从 0x%h 写 %0d 个字用了 %0d 次 burst，%0d 次就够了", a, n, bursts - b0, least);
    endtask

    initial begin
        $dumpfile("build/ex_axi_writer.vcd");
        $dumpvars(0, tb_axi_writer);
        for (int i = 0; i < 4096; i++) begin mem.mem[i] = 32'hdead_0000 + i; book[i] = 32'hdead_0000 + i; end
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        run(32'h0000, 1);
        run(32'h0010, 16);
        run(32'h0100, 40);
        run(32'h0ff0, 12);                                // 跨 4 KB 边界
        if (error !== 1'b0) $fatal(1, "FAIL  axi_writer：没有出错，error 却是 1");
        stall = 50;
        repeat (40) run(32'(($unsigned($random(seed)) % 3800) * 4), 1 + int'($unsigned($random(seed)) % 100));
        picky = 1'b1;
        run(32'h0200, 1);
        run(32'h0ff8, 30);
        repeat (20) run(32'(($unsigned($random(seed)) % 3800) * 4), 1 + int'($unsigned($random(seed)) % 60));
        if (error !== 1'b0) $fatal(1, "FAIL  axi_writer：没有出错，error 却是 1");
        run(32'hffff_fff0, 12);                           // 前 4 个字没有内存，响应是 DECERR；绕回 0 以后的 8 个字正常
        if (error !== 1'b1) $fatal(1, "FAIL  axi_writer：第一次 burst 的响应是 DECERR，后一次是 OKAY，error 应当是 1，现在是 %b", error);
        $display("PASS  axi_writer：%0d 次 burst", bursts);
        $finish;
    end
    initial begin
        #4_000_000;
        $fatal(1, "FAIL  axi_writer：等太久了，有一个通道一直没有握手");
    end
endmodule
