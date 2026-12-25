// 两个核随机读写同一小片内存。查三件事：
//   值    每次读到的，都是全系统里最后一次写进去的
//   规矩  一行要是在某个 cache 里是 M 或 E，别的 cache 里就不许有它
//   进度  谁都不许一直等下去
`timescale 1ns/1ps
`ifndef MESI
`define MESI 0
`endif
module tb_two_cores;
    localparam int AW = 8, LINES = 4, WORDS = 4;
    localparam int OW = $clog2(WORDS), IW = $clog2(LINES), LA = AW - OW;
    localparam logic [1:0] I = 2'd0, E = 2'd2, M = 2'd3;
    logic               clk = 1'b0, rst;
    logic [1:0]         req, we, ready;
    logic [1:0][AW-1:0] addr;
    logic [1:0][31:0]   wdata, rdata;
    logic               bus_busy, bus_who;
    logic [1:0]         bus_kind;
    logic [LA-1:0]      bus_line;
    two_cores #(.AW(AW), .LINES(LINES), .WORDS(WORDS), .MESI(1'(`MESI))) dut (.*);
    always #5 clk = ~clk;

    integer seed = 1;
    function automatic int rnd(input int most);         // 0 – most
        rnd = int'($unsigned($random(seed)) % (most + 1));
    endfunction

    // 看波形用：盯住 0x40 所在的那一行，两个核里各是什么状态
    localparam logic [LA-1:0] EYE = LA'(16);            // 字地址 64 – 67
    logic [1:0] st0, st1;
    assign st0 = dut.g_core[0].c.tag[EYE[IW-1:0]] == EYE[LA-1:IW] ? dut.g_core[0].c.state[EYE[IW-1:0]] : I;
    assign st1 = dut.g_core[1].c.tag[EYE[IW-1:0]] == EYE[LA-1:IW] ? dut.g_core[1].c.state[EYE[IW-1:0]] : I;
    logic        req0, req1, we0, we1, ready0, ready1;
    logic [31:0] rdata0, rdata1;
    assign {req1, req0, we1, we0, ready1, ready0} = {req, we, ready};
    assign {rdata1, rdata0} = rdata;
    logic [2:0]  bus_op;                                // 0 = 空闲，1 – 4 = RD、RDX、UPG、WB
    assign bus_op = bus_busy ? 3'd1 + 3'(bus_kind) : 3'd0;

    // ── 检查 ──
    logic [31:0] gold [2 ** AW];
    int          done [2], wait_n [2], kinds [4];
    int          cycles = 0;
    logic [1:0]  a, b;
    always @(posedge clk) if (rst === 1'b0) begin
        cycles++;
        if ($isunknown({ready, bus_busy})) $fatal(1, "%0t ps：控制信号里有 x", $time);
        if (bus_busy) kinds[bus_kind]++;
        // 同一个周期里做完的一读一写：读的算在写的前面
        for (int k = 0; k < 2; k++) if (req[k] && ready[k] && !we[k] && rdata[k] !== gold[addr[k]])
            $fatal(1, "%0t ps：核 %0d 从 %0d 读到 %h，最后写进去的是 %h", $time, k, addr[k], rdata[k], gold[addr[k]]);
        if (req == 2'b11 && ready == 2'b11 && we == 2'b11 && addr[0] == addr[1])
            $fatal(1, "%0t ps：两个核在同一个周期写了同一个字 %0d", $time, addr[0]);
        for (int k = 0; k < 2; k++) if (req[k] && ready[k]) begin
            if (we[k]) gold[addr[k]] = wdata[k];
            done[k]++;
        end
        for (int k = 0; k < 2; k++) begin
            wait_n[k] = req[k] && !ready[k] ? wait_n[k] + 1 : 0;
            if (wait_n[k] > 50) $fatal(1, "%0t ps：核 %0d 等了 50 个周期，还没有轮到", $time, k);
        end
        for (int s = 0; s < LINES; s++) begin
            a = dut.g_core[0].c.state[s];
            b = dut.g_core[1].c.state[s];
            if (a != I && b != I && dut.g_core[0].c.tag[s] == dut.g_core[1].c.tag[s] && (a == M || a == E || b == M || b == E))
                $fatal(1, "%0t ps：第 %0d 格两边都有同一行，状态是 %0d 和 %0d", $time, s, a, b);
        end
    end

    // ── 两个核各自不停地读写 ──
    task automatic access(input int k, input bit w, input int at, input logic [31:0] d);
        @(negedge clk) req[k] = 1'b1;
        we[k]    = w;
        addr[k]  = AW'(at);
        wdata[k] = w ? d : 'x;
        @(posedge clk);
        while (!ready[k]) @(posedge clk);
        @(negedge clk) req[k] = 1'b0;                   // 让波形里一次是一次
    endtask
    task automatic core(input int k, input int n);
        int at;
        repeat (n) begin
            at = rnd(7) == 0 ? rnd(2 ** AW - 1) : 64 + rnd(3) * 16 + rnd(3);        // 大多挤在 index 相同的四行里
            @(negedge clk) req[k] = 1'b1;
            we[k]    = rnd(2) == 0;
            addr[k]  = AW'(at);
            wdata[k] = $random(seed);
            @(posedge clk);
            while (!ready[k]) @(posedge clk);
            if (rnd(3) == 0) begin
                @(negedge clk) req[k] = 1'b0;
                repeat (rnd(3)) @(negedge clk);
            end
        end
        @(negedge clk) req[k] = 1'b0;
    endtask

    string name;
    initial begin
        if (`MESI) name = "MESI"; else name = "MSI";
        $dumpfile("build/two_cores.vcd");
        $dumpvars(1, tb_two_cores);
        for (int i = 0; i < 2 ** AW; i++) begin
            gold[i] = 32'(i) * 32'h0101_0101;
            dut.mem[i / WORDS][32 * (i % WORDS) +: 32] = gold[i];
        end
        for (int k = 0; k < 2; k++) begin done[k] = 0; wait_n[k] = 0; end
        for (int k = 0; k < 4; k++) kinds[k] = 0;
        req = '0; we = '0; addr = '0; wdata = '0;
        rst = 1'b1;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        // 固定的开头，看波形用：同一个字，两个核轮流读写
        access(0, 1'b0, 64, '0);
        access(0, 1'b1, 64, 32'h0000_0001);
        access(1, 1'b0, 64, '0);
        access(1, 1'b1, 64, 32'h0000_0002);
        access(0, 1'b0, 64, '0);
        fork
            core(0, 20000);
            core(1, 20000);
        join
        $display("PASS  two_cores（%s）：%0d 次读写都对。总线：读 %0d，读并独占 %0d，只要作废 %0d，写回 %0d；共 %0d 个周期",
                 name, done[0] + done[1], kinds[0], kinds[1], kinds[2], kinds[3], cycles);
        $finish;
    end
endmodule
