// axil_ticket 的测试台。主设备在 tb/axil_master.sv，五个通道各走各的，还有人盯着规矩。
//   平时：先演示三种到达次序，再让五个通道各自随机停顿，跑几百次
//   +polite：客气的主设备。地址和数据总在同一个周期给，ready 永远是 1，一次做完再做下一次
`timescale 1ns/1ps
module tb_axil_ticket;
    logic        clk = 1'b0, rst = 1'b1;
    logic        awvalid, awready, wvalid, wready, bvalid, bready, arvalid, arready, rvalid, rready;
    logic [31:0] awaddr, wdata, araddr, rdata;
    logic [3:0]  wstrb;
    logic [1:0]  bresp, rresp;
    always #5 clk = ~clk;

    axil_ticket dut (.*);
    axil_master #(.NAME("axil_ticket")) m (.*);

    logic [31:0] got, last;
    logic [1:0]  code, bcode;
    int          t0, t1;
    task automatic want(input logic [31:0] v, input string what);
        if (got !== v || code !== 2'b00) $fatal(1, "FAIL  axil_ticket：%s，读到 %0d（resp = %b），应当是 %0d", what, got, code, v);
    endtask
    task automatic wait_n(input int n);
        repeat (n) @(negedge clk);
    endtask

    localparam int N = 200;
    localparam logic [31:0] NEXT = 32'h0, TAKEN = 32'h4;

    initial begin
        $dumpfile("build/axil_ticket.vcd");
        $dumpvars(0, tb_axil_ticket);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;

        if ($test$plusargs("polite")) begin
            for (int i = 0; i < 20; i++) begin
                m.write(NEXT, 32'(100 * i), bcode);
                for (int k = 0; k < 3; k++) begin m.read(NEXT, got, code); want(100 * i + k, "客气的读"); end
            end
            t0 = int'($time);
            fork
                for (int i = 0; i < 8; i++) m.ar(NEXT);
                for (int i = 0; i < 8; i++) m.r(got, code);
            join
            t1 = int'($time);
            fork
                for (int i = 0; i < 8; i++) m.aw(NEXT);
                for (int i = 0; i < 8; i++) m.w(32'(i), 4'hf);
                for (int i = 0; i < 8; i++) m.b(bcode);
            join
            $display("连着读 8 次用了 %0d 个周期，连着写 8 次用了 %0d 个周期", (t1 - t0) / 10, (int'($time) - t1) / 10);
            $display("PASS  axil_ticket：客气的主设备没有发现问题");
            $finish;
        end

        // ── 演示：地址先到；数据先到；一起到，但 B 过几个周期才有人取 ──
        fork m.aw(NEXT); begin wait_n(2); m.w(32'd40, 4'hf); end m.b(bcode); join
        fork begin wait_n(2); m.aw(NEXT); end m.w(32'd50, 4'hf); m.b(bcode); join
        fork m.aw(NEXT); m.w(32'd60, 4'hf); begin wait_n(4); m.b(bcode); end join
        fork m.ar(NEXT); begin wait_n(3); m.r(got, code); end join
        want(32'd60, "演示里的读");
        m.read(TAKEN, got, code);  want(32'd1, "演示里的 TAKEN");
        m.read(32'h8, got, code);
        if (code !== 2'b10) $fatal(1, "FAIL  axil_ticket：不存在的寄存器应当回答 SLVERR");
        wait_n(2);

        // ── 随机一：只读，号码必须一个接一个 ──
        m.stall = 50;
        fork
            for (int i = 0; i < N; i++) m.ar(NEXT);
            for (int i = 0; i < N; i++) begin m.r(got, code); want(61 + i, "随机读"); end
        join
        // ── 随机二：连着写，同时有人在读 TAKEN。每次写都要有一个 B；最后一次写的值留下 ──
        fork
            for (int i = 0; i < N; i++) m.aw(NEXT);
            for (int i = 0; i < N; i++) begin last = $random(m.seed); m.w(last, 4'hf); end
            for (int i = 0; i < N; i++) m.b(bcode);
            for (int i = 0; i < N; i++) m.ar(TAKEN);
            for (int i = 0; i < N; i++) begin m.r(got, code); want(1 + N, "随机写的时候读 TAKEN"); end
        join
        m.read(NEXT, got, code);  want(last, "最后一次写之后");
        // ── 随机三：一边读 NEXT 一边写 NEXT。谁先谁后没有保证，所以只查规矩和响应的个数；这次看见 valid 才举 ready ──
        m.shy = 1'b1;
        fork
            for (int i = 0; i < N; i++) m.aw(NEXT);
            for (int i = 0; i < N; i++) m.w($random(m.seed), 4'hf);
            for (int i = 0; i < N; i++) m.b(bcode);
            for (int i = 0; i < N; i++) m.ar(NEXT);
            for (int i = 0; i < N; i++) m.r(got, code);
        join
        m.shy = 1'b0;
        // ── 按字节写 ──
        m.write(NEXT, 32'hffff_ffff, bcode);
        fork m.aw(NEXT); m.w(32'h0012_0000, 4'b0100); m.b(bcode); join
        m.read(NEXT, got, code);  want(32'hff12_ffff, "只写一个字节之后");
        $display("PASS  axil_ticket：%0d 次读、%0d 次写，每次都恰好生效一次", 3 * N + 5, 2 * N + 5);
        $finish;
    end

    initial begin
        #200_000;
        $fatal(1, "FAIL  axil_ticket：等太久了，有一个通道卡住了");
    end
endmodule
