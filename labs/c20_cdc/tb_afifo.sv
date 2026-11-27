// 异步 FIFO / 握手过桥 共用的测试台：两个无关的时钟，随机写、随机读，和一个队列模型逐个比对。
//   make sim-afifo [META=1] PLUS="+tw=10 +tr=7.3 +n=5000 +push=70 +pop=70 +seed=1"
//   make sim-afifo META=1 DUT=bugs/afifo_bin.sv         指针按二进制过同步器的错误版本
//   make sim-cdc_hs [META=1]                            同一个测试台，被测电路换成握手过桥
`timescale 1ns/1ps
module tb_afifo;
    localparam int WIDTH = 8;
    localparam int DEPTH = 8;

    real tw = 10.0, tr = 7.3;       // 写时钟、读时钟的周期（ns）
    int  n = 5000, seed = 1, p_push = 70, p_pop = 70;
    real window = 1.0;              // 亚稳态模型的随机种子（就是上面的 seed）和窗口（ns），META=1 时才用得到
    bit  ok;
    bit  nocount = 1'b0;            // +nocount：不检查 out_count，只比对读出来的数据

    logic                   wclk = 1'b0, rclk = 1'b0, wrst = 1'b1, rrst = 1'b1;
    logic                   in_valid = 1'b0, in_ready, out_valid, out_ready = 1'b0;
    logic [WIDTH-1:0]       in_data = '0, out_data;
    logic [$clog2(DEPTH):0] out_count;

`ifdef TB_HS
    cdc_hs #(.W(WIDTH)) dut (.clk_a(wclk), .rst_a(wrst), .a_valid(in_valid), .a_ready(in_ready), .a_data(in_data),
                             .clk_b(rclk), .rst_b(rrst), .b_valid(out_valid), .b_ready(out_ready), .b_data(out_data));
    assign out_count = out_valid;                       // 握手过桥一次只有一个字
`else
    afifo #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (.*);
`endif

    always #(tw / 2) wclk = ~wclk;
    always #(tr / 2) rclk = ~rclk;

    // 测试台自己的随机数（激励用），和 cdc_sim 里那枚硬币各用各的
    int unsigned rng;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    // ── 参考模型：一个队列。写进去的记在队尾，读出来的应当是队首 ──
    logic [WIDTH-1:0] model [$];
    logic [WIDTH-1:0] want;
    int pushes = 0, pops = 0, errors = 0, peak = 0, stalls = 0;

    always @(posedge wclk) if (!wrst) begin
        if (in_valid && in_ready) begin
            model.push_back(in_data);
            pushes++;
            if (model.size() > peak) peak = model.size();
        end
        if (in_valid && !in_ready) stalls++;
    end

    always @(posedge rclk) if (!rrst) begin
        // 读出端报的“能读几个”可以偏少（它看到的写指针是旧的），但绝不能比真正存着的多
        if (out_count > model.size() && !nocount) begin
            if (errors < 3) $display("FAIL  %0t：读出端说能读 %0d 个，实际只存着 %0d 个", $time, out_count, model.size());
            errors++;
        end
        if (out_valid && out_ready) begin
            pops++;
            if (model.size() == 0) begin
                if (errors < 3) $display("FAIL  %0t：读出 %h，但写进去的都已经读完了", $time, out_data);
                errors++;
            end else begin
                want = model.pop_front();
                if (out_data !== want) begin
                    if (errors < 3) $display("FAIL  %0t：第 %0d 次读出 %h，应为 %h", $time, pops, out_data, want);
                    errors++;
                end
            end
        end
    end

    // ── 激励：写入端在 wclk 的下降沿换值，读出端在 rclk 的下降沿换值 ──
    always @(negedge wclk) if (!wrst) begin
        if (!(in_valid && !in_ready)) begin             // 上一个还没被接收，就保持不变（valid / ready 的规矩）
            in_valid <= (pushes + int'(in_valid && in_ready) < n) && (rnd() % 100 < p_push);
            in_data  <= WIDTH'(rnd());
        end
    end
    always @(negedge rclk) if (!rrst) out_ready <= (rnd() % 100 < p_pop);

    initial begin
        void'($value$plusargs("tw=%f", tw));
        void'($value$plusargs("tr=%f", tr));
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("seed=%d", seed));
        void'($value$plusargs("push=%d", p_push));
        void'($value$plusargs("pop=%d", p_pop));
        rng = 32'h85EB_CA6B * (seed + 1);
        void'($value$plusargs("window=%f", window));
        nocount = $test$plusargs("nocount");
        ok  = cdc_sim::setup(seed, window);
        if ($test$plusargs("wave")) begin
            $dumpfile("build/afifo.vcd");
            $dumpvars(0, tb_afifo);
        end
        #1;
        repeat (6) @(posedge wclk);                     // 复位保持几拍：两边同步器里的旧值都流干净
        repeat (6) @(posedge rclk);
        @(negedge wclk) wrst = 1'b0;
        @(negedge rclk) rrst = 1'b0;
        fork
            begin : work
                wait (pops >= n || errors != 0);
                repeat (4) @(posedge rclk);
            end
            begin : watchdog
                #(1000.0 * n * (tw + tr));
                $display("FAIL  超时：写入 %0d 个，读出 %0d 个", pushes, pops);
                errors++;
            end
        join_any
        disable fork;
        $display("wclk %0.1f ns，rclk %0.1f ns：写入 %0d 个，读出 %0d 个；最多同时存着 %0d 个，写入端因为满等了 %0d 拍",
                 tw, tr, pushes, pops, peak, stalls);
        if (pops > 0) $display("平均每 %0.1f ns 送过去一个", $realtime / pops);
        if (errors != 0) $fatal(1, "tb_afifo：读出来的和写进去的对不上（%0d 处）", errors);
        $display("PASS  tb_afifo");
        $finish;
    end
endmodule
