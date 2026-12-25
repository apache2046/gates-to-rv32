// 数据 cache 的测试台零件：一边扮演不停读写的处理器，一边扮演时快时慢的存储器。
// 查三件事：每次读到的都是最后一次写进去的；miss 和写回的次数与参考模型一样；
// 最后把整片内存读一遍，逼它把改过的行都写回去，再拿真正的内存和参考内存逐字对照。
`timescale 1ns/1ps
module dcache_bench #(
    parameter string NAME  = "dcache",
    parameter int    LINES = 64,
    parameter int    WORDS = 4,
    parameter int    MAX_CYCLES = 0                     // 不为 0：整个测试用的周期数不许超过它
) (
    output logic        clk, rst, req, we,
    output logic [31:2] addr,
    output logic [3:0]  wstrb,
    output logic [31:0] wdata,
    input  logic        ready, valid,
    input  logic [31:0] rdata,
    input  logic        mem_req, mem_we,
    input  logic [31:0] mem_addr,
    output logic        mem_ack, mem_rvalid,
    output logic [31:0] mem_rdata,
    input  logic        mem_wvalid,
    output logic        mem_wready,
    input  logic [31:0] mem_wdata,
    input  logic        miss, writeback
);
    localparam int OW   = $clog2(WORDS);
    localparam int SPAN = LINES * WORDS;                // 隔这么多个字的两个地址 index 相同
    localparam int TAGS = 16;
    localparam int SIZE = SPAN * TAGS;                  // 用到的内存有几个字
    localparam logic [31:2] BASE = 30'h2000_0000;       // 0x8000_0000

    logic [31:0] mem  [SIZE];                           // 真正的内存：只有写回才会改它
    logic [31:0] gold [SIZE];                           // 参考内存：没有 cache 的话，内存现在应当是什么样

    integer seed_cpu = 1, seed_mem = 2;
    function automatic int rnd_cpu(input int most);     // 0 – most
        rnd_cpu = int'($unsigned($random(seed_cpu)) % (most + 1));
    endfunction
    function automatic int rnd_mem(input int most);
        rnd_mem = int'($unsigned($random(seed_mem)) % (most + 1));
    endfunction

    initial clk = 1'b0;
    always #5 clk = ~clk;

    // ── 参考模型：直接映射，只记每格里是哪一行、改过没有 ──
    int          m_line [LINES];                        // 行号；-1 是空的
    logic        m_dirty [LINES];
    int          ref_misses, ref_writebacks, dut_misses, dut_writebacks;
    task automatic m_access(input bit write, input int line);
        int i;
        i = line % LINES;
        if (m_line[i] != line) begin
            ref_misses++;
            if (m_line[i] >= 0 && m_dirty[i]) ref_writebacks++;
            m_line[i]  = line;
            m_dirty[i] = 1'b0;
        end
        if (write) m_dirty[i] = 1'b1;
    endtask

    // ── 盯着处理器一侧 ──
    logic        waiting, is_load;
    logic [31:0] expect_d;
    logic [31:2] expect_a;
    int          done, idle, cycles, w;
    always @(posedge clk) begin
        cycles++;
        if (rst !== 1'b0) begin
            waiting = 1'b0;
            idle = 0;
        end else begin
            if ($isunknown({ready, valid, mem_req, mem_we, mem_wvalid, miss, writeback}))
                $fatal(1, "%0t ps：控制信号里有 x（ready valid mem_req mem_we mem_wvalid miss writeback = %b）", $time,
                       {ready, valid, mem_req, mem_we, mem_wvalid, miss, writeback});
            if (miss) dut_misses++;
            if (writeback) dut_writebacks++;
            if (valid) begin
                if (!waiting) $fatal(1, "%0t ps：没有人在等，valid 却是 1", $time);
                if (is_load && rdata !== expect_d)
                    $fatal(1, "%0t ps：从 %h 读到 %h，最后写进去的是 %h", $time, {expect_a, 2'b00}, rdata, expect_d);
                waiting = 1'b0;
                done++;
            end
            if (req && ready) begin
                if (waiting) $fatal(1, "%0t ps：上一次还没有做完，又收下了一次", $time);
                w = int'(addr - BASE);
                waiting  = 1'b1;
                is_load  = !we;
                expect_a = addr;
                expect_d = gold[w];
                if (we) for (int i = 0; i < 4; i++) if (wstrb[i]) gold[w][8*i +: 8] = wdata[8*i +: 8];
                m_access(we, w / WORDS);
            end
            idle = waiting && !valid ? idle + 1 : 0;
            if (idle > 500) $fatal(1, "%0t ps：地址 %h 等了 500 个周期，还没有做完", $time, {expect_a, 2'b00});
        end
    end

    // ── 存储器：下降沿给出应答，读和写都是一次一整行 ──
    int   ack_max, lat_min, lat_max, gap;
    int   ack_wait, lat_wait, beat, line;
    logic busy, writing;
    logic [31:0] first_addr;
    initial begin
        busy = 1'b0; mem_ack = 1'b0; mem_rvalid = 1'b0; mem_wready = 1'b0; mem_rdata = 'x; ack_wait = -1;
    end
    always @(posedge clk) if (rst === 1'b0 && mem_wvalid && mem_wready) begin
        if (!busy || !writing) $fatal(1, "%0t ps：没有写请求，却送来了数据", $time);
        if ($isunknown(mem_wdata)) $fatal(1, "%0t ps：写回的数据里有 x：%h", $time, mem_wdata);
        mem[line * WORDS + beat] = mem_wdata;
        beat++;
        if (beat == WORDS) busy = 1'b0;
    end
    always @(negedge clk) begin
        mem_ack    = 1'b0;
        mem_rvalid = 1'b0;
        mem_wready = 1'b0;
        mem_rdata  = 'x;
        if (rst !== 1'b0) begin
            busy = 1'b0;
            ack_wait = -1;
        end else if (busy) begin
            if (mem_req) $fatal(1, "%0t ps：上一行还没有搬完，又发了请求", $time);
            if (writing) mem_wready = rnd_mem(99) >= gap;
            else if (lat_wait > 0) lat_wait--;
            else begin
                mem_rvalid = 1'b1;
                mem_rdata  = mem[line * WORDS + beat];
                beat++;
                if (beat == WORDS) busy = 1'b0;
                else if (rnd_mem(99) < gap) lat_wait = 1;
            end
        end else if (mem_req === 1'b1) begin
            if (ack_wait < 0) begin
                ack_wait = rnd_mem(ack_max);
                first_addr = mem_addr;
            end
            if (mem_addr !== first_addr) $fatal(1, "%0t ps：等应答的时候，请求的地址从 %h 变成了 %h", $time, first_addr, mem_addr);
            if (ack_wait == 0) begin
                if (mem_addr[2+OW-1:0] != '0) $fatal(1, "%0t ps：请求的地址 %h 不是行首", $time, mem_addr);
                line = int'(mem_addr[31:2] - BASE) / WORDS;
                if (line < 0 || line >= SIZE / WORDS) $fatal(1, "%0t ps：请求的地址 %h 没有人用过", $time, mem_addr);
                mem_ack  = 1'b1;
                busy     = 1'b1;
                writing  = mem_we;
                beat     = 0;
                lat_wait = lat_min + rnd_mem(lat_max - lat_min) - 1;
                ack_wait = -1;
            end else ack_wait--;
        end
    end

    // ── 处理器：给一次访问，直到被收下 ──
    task automatic access(input bit write, input int word, input logic [3:0] strb, input logic [31:0] d);
        @(negedge clk) req = 1'b1;
        we    = write;
        addr  = BASE + 30'(word);
        wstrb = write ? strb : 'x;                      // 读的时候这两样没有意义，给 x：谁要是用了就看得出来
        wdata = write ? d : 'x;
        @(posedge clk);
        while (!ready) @(posedge clk);
    endtask
    task automatic pause(input int n);
        repeat (n) @(negedge clk) req = 1'b0;
    endtask
    task automatic drain();
        @(negedge clk) req = 1'b0;
        @(posedge clk);
        while (waiting) @(posedge clk);
    endtask
    task automatic compare();
        drain();
        if (dut_misses != ref_misses || dut_writebacks != ref_writebacks)
            $fatal(1, "%0t ps：miss %0d 次、写回 %0d 次，参考模型是 %0d 次、%0d 次", $time, dut_misses, dut_writebacks, ref_misses, ref_writebacks);
    endtask

    // 像程序那样读写：在几小块里来回，几块的 index 又常常相同；刚写过的常常马上读
    int word, last_word;
    task automatic program_like(input int n, input int idle_percent);
        repeat (n) begin
            case (rnd_cpu(3))
                0: word = last_word;
                1: word = (last_word + 1) % SIZE;
                2: word = rnd_cpu(TAGS - 1) * SPAN + rnd_cpu(31);
                default: word = rnd_cpu(3) * SPAN + rnd_cpu(SPAN - 1);
            endcase
            last_word = word;
            case (rnd_cpu(5))
                0, 1: access(1'b1, word, 4'b1111, $random(seed_cpu));
                2:    access(1'b1, word, 4'($random(seed_cpu)), $random(seed_cpu));      // 只写其中几个字节，也可能一个都不写
                default: access(1'b0, word, '0, '0);
            endcase
            if (rnd_cpu(99) < idle_percent) pause(rnd_cpu(3) + 1);
        end
    endtask

    int n_plus;
    initial begin
        done = 0; cycles = 0; last_word = 0;
        dut_misses = 0; dut_writebacks = 0; ref_misses = 0; ref_writebacks = 0;
        for (int i = 0; i < SIZE; i++) begin
            mem[i]  = {BASE + 30'(i), 2'b00} * 32'h9E37_79B1 ^ 32'h5A5A_0F0F;
            gold[i] = mem[i];
        end
        for (int i = 0; i < LINES; i++) begin m_line[i] = -1; m_dirty[i] = 1'b0; end
        req = 1'b0; we = 1'b0; addr = BASE; wstrb = '0; wdata = '0;
        ack_max = 0; lat_min = 4; lat_max = 4; gap = 0;
        rst = 1'b1;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        // 固定的开头，看波形用
        access(1'b1, 64, 4'b1111, 32'h1111_1111);       // 写 0x8000_0100：miss，先取整行再写
        access(1'b0, 64, '0, '0);                       // 马上读同一个字
        access(1'b1, 65, 4'b0010, 32'h0000_2200);       // 只写一个字节
        access(1'b0, 64 + SPAN, '0, '0);                // index 相同的另一行：旧行改过，先写回
        access(1'b0, 65, '0, '0);                       // 再取回来，刚才写的那个字节要在
        compare();
        if (!$value$plusargs("n=%d", n_plus)) n_plus = 20000;
        for (int k = 0; k < 5; k++) begin
            ack_max = k; lat_min = 1; lat_max = 2 + 4 * k; gap = 10 * k;
            program_like(n_plus / 5, 15 * k);
            compare();
        end
        // 把整片内存顺着读一遍：改过的行全都会被换走，也就全都写回去了
        for (int i = 0; i < SIZE; i++) access(1'b0, i, '0, '0);
        compare();
        for (int i = 0; i < SIZE; i++)
            if (mem[i] !== gold[i])
                $fatal(1, "全部写回以后，内存的 %h 是 %h，应当是 %h", {BASE + 30'(i), 2'b00}, mem[i], gold[i]);
        if (MAX_CYCLES != 0 && cycles > MAX_CYCLES)
            $fatal(1, "读写全都对，但用了 %0d 个周期，要求不超过 %0d", cycles, MAX_CYCLES);
        $display("PASS  %s：%0d 次读写全对，miss %0d 次、写回 %0d 次，和参考模型一致，共 %0d 个周期", NAME, done, dut_misses, dut_writebacks, cycles);
        $finish;
    end
endmodule
