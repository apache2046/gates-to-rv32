// 只读 cache 的通用测试台零件：一边扮演不停取指的处理器，一边扮演又慢又时快时慢的存储器。
// 每个取回来的字都和存储器里的比；最后再和参考模型比 miss 的次数：字全对、miss 却偏多，也算错。
`timescale 1ns/1ps
module icache_bench #(
    parameter string NAME  = "icache",
    parameter int    LINES = 64,                        // 一共多少行，不分路
    parameter int    WORDS = 4,
    parameter int    WAYS  = 1,
    parameter int    MAX_CYCLES = 0                     // 不为 0：整个测试用的周期数不许超过它
) (
    output logic        clk, rst, req,
    output logic [31:2] addr,
    input  logic        ready, valid,
    input  logic [31:0] rdata,
    input  logic        mem_req,
    input  logic [31:0] mem_addr,
    output logic        mem_ack, mem_rvalid,
    output logic [31:0] mem_rdata,
    input  logic        miss
);
    localparam int OW   = $clog2(WORDS);
    localparam int SETS = LINES / WAYS;
    localparam int SPAN = LINES * WORDS;                // cache 一共多少个字：隔这么远的两个地址 index 相同

    // 存储器的内容不用真的存：由地址算出来，每个字都不同
    function automatic logic [31:0] content(input logic [31:2] a);
        content = {a, 2'b00} * 32'h9E37_79B1 ^ 32'h5A5A_0F0F;
    endfunction

    // 处理器和存储器各用一串随机数：换一份设计，取指的地址还是同一串，周期数才好比
    integer seed_cpu = 1, seed_mem = 2;
    function automatic int rnd_cpu(input int most);     // 0 – most
        rnd_cpu = int'($unsigned($random(seed_cpu)) % (most + 1));
    endfunction
    function automatic int rnd_mem(input int most);
        rnd_mem = int'($unsigned($random(seed_mem)) % (most + 1));
    endfunction

    initial clk = 1'b0;
    always #5 clk = ~clk;

    // ── 参考模型：每组几个行号，按最近用过的时刻排先后，和 cachesim.py 是同一个算法 ──
    logic [31:2+OW] m_line [SETS][WAYS];
    logic           m_used [SETS][WAYS];
    int             m_time [SETS][WAYS];
    int             now;
    task automatic m_clear();
        for (int s = 0; s < SETS; s++) for (int w = 0; w < WAYS; w++) m_used[s][w] = 1'b0;
    endtask
    task automatic m_access(input logic [31:2] a, output bit is_miss);
        int s, pick;
        s = int'(a[31:2+OW] % SETS);
        now++;
        is_miss = 1'b1;
        pick = 0;
        for (int w = 0; w < WAYS; w++)
            if (m_used[s][w] && m_line[s][w] == a[31:2+OW]) begin
                is_miss = 1'b0;
                pick = w;
            end
        if (is_miss)                                    // 有空位用空位，没有就换掉最久没用的
            for (int w = 0; w < WAYS; w++)
                if (m_used[s][pick] && (!m_used[s][w] || m_time[s][w] < m_time[s][pick])) pick = w;
        m_line[s][pick] = a[31:2+OW];
        m_used[s][pick] = 1'b1;
        m_time[s][pick] = now;
    endtask

    // ── 盯着处理器一侧：时钟沿上采样，用的都是沿之前的值 ──
    logic        waiting;                               // 收下了一个地址，数据还没有来
    logic [31:2] expect_a;
    int          fetches, dut_misses, ref_misses, idle, cycles;
    bit          m;
    always @(posedge clk) begin
        cycles++;
        if (rst !== 1'b0) begin
            waiting = 1'b0;
            idle = 0;
        end else begin
            if ($isunknown({ready, valid, mem_req, miss})) $fatal(1, "%0t ps：控制信号里有 x（ready valid mem_req miss = %b）", $time, {ready, valid, mem_req, miss});
            if (miss) dut_misses++;
            if (valid) begin
                if (!waiting) $fatal(1, "%0t ps：没有人在等，valid 却是 1", $time);
                if (rdata !== content(expect_a))
                    $fatal(1, "%0t ps：地址 %h 取到 %h，应当是 %h", $time, {expect_a, 2'b00}, rdata, content(expect_a));
                waiting = 1'b0;
                fetches++;
            end
            if (req && ready) begin
                if (waiting) $fatal(1, "%0t ps：上一个字还没有给，又收下了新地址", $time);
                waiting  = 1'b1;
                expect_a = addr;
                m_access(addr, m);
                if (m) ref_misses++;
            end
            idle = waiting && !valid ? idle + 1 : 0;
            if (idle > 500) $fatal(1, "%0t ps：地址 %h 等了 500 个周期，没有数据", $time, {expect_a, 2'b00});
        end
    end

    // ── 存储器：下降沿给出应答。时间由下面几个数决定 ──
    int   ack_max, lat_min, lat_max, gap;               // 最多晚几个周期接受；第一个字隔几个周期；每个字之后空一拍的百分比
    int   ack_wait, lat_wait, beat;
    logic busy;
    logic [31:2] line;
    logic [31:0] first_addr;
    initial begin
        busy = 1'b0; mem_ack = 1'b0; mem_rvalid = 1'b0; mem_rdata = 'x; ack_wait = -1;
    end
    always @(negedge clk) begin
        mem_ack = 1'b0;
        mem_rvalid = 1'b0;
        mem_rdata = 'x;
        if (rst !== 1'b0) begin
            busy = 1'b0;
            ack_wait = -1;
        end else if (busy) begin                        // 正在送一整行
            if (mem_req) $fatal(1, "%0t ps：上一行还没有送完，又发了请求", $time);
            if (lat_wait > 0) lat_wait--;
            else begin
                mem_rvalid = 1'b1;
                mem_rdata  = content(line + 30'(beat));
                beat++;
                if (beat == WORDS) busy = 1'b0;
                else if (rnd_mem(99) < gap) lat_wait = 1;
            end
        end else if (mem_req === 1'b1) begin
            if (ack_wait < 0) begin
                ack_wait = rnd_mem(ack_max);
                first_addr = mem_addr;
                if (mem_addr[2+OW-1:0] != '0) $fatal(1, "%0t ps：请求的地址 %h 不是行首", $time, mem_addr);
            end
            if (mem_addr !== first_addr) $fatal(1, "%0t ps：等应答的时候，请求的地址变了", $time);
            if (ack_wait == 0) begin
                mem_ack  = 1'b1;
                busy     = 1'b1;
                line     = mem_addr[31:2];
                beat     = 0;
                lat_wait = lat_min + rnd_mem(lat_max - lat_min) - 1;
                ack_wait = -1;
            end else ack_wait--;
        end else if (ack_wait >= 0) $fatal(1, "%0t ps：请求还没有被接受就撤回了", $time);
    end

    // ── 处理器：给地址，直到被收下 ──
    task automatic fetch(input logic [31:2] a);
        @(negedge clk) req = 1'b1;
        addr = a;
        @(posedge clk);
        while (!ready) @(posedge clk);
    endtask
    task automatic pause(input int n);
        repeat (n) @(negedge clk) req = 1'b0;
    endtask
    task automatic drain();                             // 等手上的取完
        @(negedge clk) req = 1'b0;
        @(posedge clk);
        while (waiting) @(posedge clk);
    endtask
    task automatic reset();
        @(negedge clk) rst = 1'b1;
        req = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        m_clear();
        dut_misses = 0;
        ref_misses = 0;
    endtask
    task automatic compare();
        drain();
        if (dut_misses != ref_misses)
            $fatal(1, "%0t ps：miss 了 %0d 次，参考模型是 %0d 次", $time, dut_misses, ref_misses);
    endtask

    // 像程序那样取指：大多往下一条走，隔一阵跳到别处，常常跳回去过的几个地方，那几个地方 index 又相同
    logic [31:2] pc;
    task automatic program_like(input int n, input int idle_percent);
        pc = 30'h2000_0040;
        repeat (n) begin
            fetch(pc);
            pc++;
            if (rnd_cpu(7) == 0) pc = 30'h2000_0000 + 30'(rnd_cpu(5) * SPAN) + 30'(rnd_cpu(63));
            if (rnd_cpu(99) == 0) pc = 30'(rnd_cpu(32'h3FFF_FFFF));
            if (rnd_cpu(99) < idle_percent) pause(rnd_cpu(3) + 1);
        end
    endtask

    int n_plus;
    initial begin
        now = 0; fetches = 0; cycles = 0;
        req = 1'b0; addr = '0;
        ack_max = 0; lat_min = 4; lat_max = 4; gap = 0;
        reset();
        // 固定的开头，看波形用：顺着取两行，再取一遍，然后换一个 index 相同的地址，再回来
        for (int i = 0; i < 2 * WORDS; i++) fetch(30'h2000_0040 + 30'(i));
        for (int i = 0; i < 4; i++) fetch(30'h2000_0040 + 30'(i));
        fetch(30'h2000_0040 + 30'(SPAN));
        fetch(30'h2000_0040);
        compare();
        // 随机：存储器时快时慢，处理器时忙时闲；中途复位两次，一次选在 refill 的半路上
        if (!$value$plusargs("n=%d", n_plus)) n_plus = 20000;
        for (int k = 0; k < 6; k++) begin
            ack_max = k; lat_min = 1; lat_max = 2 + 4 * k; gap = 10 * k;
            program_like(n_plus / 6, 15 * k);
            if (k == 2) begin                           // 半路复位
                drain();
                fetch(30'h0123_4567);
                repeat (4) @(negedge clk);
                reset();
            end else compare();
            if (k == 4) reset();
        end
        if (MAX_CYCLES != 0 && cycles > MAX_CYCLES)
            $fatal(1, "字全都对，但用了 %0d 个周期，要求不超过 %0d", cycles, MAX_CYCLES);
        $display("PASS  %s：%0d 次取指全对，miss 的次数和参考模型一致，共 %0d 个周期", NAME, fetches, cycles);
        $finish;
    end
endmodule
