// 异步 FIFO 和握手过桥共用的测试台主体：造两个没有关系的时钟，随机写、随机读，和一个队列模型逐个比对。
// 旋钮（写在 PLUS="…" 里）：
//   +tw=10 +tr=7.3       写时钟、读时钟的周期（ns）          +n=5000        送多少个字
//   +push=70 +pop=70     想写、想读的周期各占百分之几        +nocount       不检查 out_count，只比对读出来的数据
//   +stop=13             写完第 13 个字，写时钟停 1000 ns：停着的时候，写进去的字也应当都能到对面
//   +halfrst             送到一半，只把写入端复位一次
`timescale 1ns/1ps
module cross_bench #(
    parameter int    WIDTH = 8,
    parameter int    CW    = 4,                     // out_count 的位宽
    parameter string NAME  = "afifo"
) (
    output logic             wclk,
    output logic             wrst,
    output logic             in_valid,
    input  logic             in_ready,
    output logic [WIDTH-1:0] in_data,
    output logic             rclk,
    output logic             rrst,
    input  logic             out_valid,
    output logic             out_ready,
    input  logic [WIDTH-1:0] out_data,
    input  logic [CW-1:0]    out_count
);
    real tw = 10.0, tr = 7.3;
    int  n = 5000, p_push = 70, p_pop = 70, stop = 0;
    bit  nocount = 1'b0;

    // ── 参考模型：一个队列。写进去的记在队尾，读出来的应当是队首 ──
    logic [WIDTH-1:0] model [$];
    logic [WIDTH-1:0] want;
    int  pushes = 0, pops = 0, errors = 0, peak = 0, stalls = 0;
    bit  timing = 1'b0;                             // 往空的一边写了一个字，正在量多久以后对面才看见
    real t_push = 0, t_start = 0, lat = 0, lat_min = 1e9, lat_max = 0;

    initial begin
        wclk = 1'b0;
        forever begin
            #(tw / 2) wclk = ~wclk;
            if (stop != 0 && pushes == stop && !wclk) begin
                stop = 0;
                #1000;
                $display("写时钟停了 1000 ns：停之前写了 %0d 个字，这时对面拿到了 %0d 个", pushes, pops);
                if (model.size() != 0) begin
                    $display("  还有 %0d 个字没有过来", model.size());
                    errors++;
                end
            end
        end
    end
    initial begin
        rclk = 1'b0;
        forever #(tr / 2) rclk = ~rclk;
    end

    always @(posedge wclk) if (!wrst) begin
        if (in_valid && in_ready) begin
            if (model.size() == 0) begin
                t_push = $realtime;
                timing = 1'b1;
            end
            model.push_back(in_data);
            pushes++;
            if (model.size() > peak) peak = model.size();
        end
        if (in_valid && !in_ready) stalls++;
    end

    always @(posedge rclk) if (!rrst) begin
        if (out_valid && timing) begin
            timing = 1'b0;
            lat    = $realtime - t_push;
            if (lat < lat_min) lat_min = lat;
            if (lat > lat_max) lat_max = lat;
        end
        // 读出端报的“能读几个”可以偏少（它看到的写指针是旧的），但绝不能比真正存着的多
        if (out_count > model.size() && !nocount) begin
            if (errors < 3) $display("  %0.1f ns：读出端说能读 %0d 个，实际只存着 %0d 个", $realtime, out_count, model.size());
            errors++;
        end
        if (out_valid && out_ready) begin
            pops++;
            if (model.size() == 0) begin
                if (errors < 3) $display("  %0.1f ns：读出了 %h，可是写进去的都已经读完了", $realtime, out_data);
                errors++;
            end else begin
                want = model.pop_front();
                if (out_data !== want) begin
                    if (errors < 3) $display("  %0.1f ns：第 %0d 个读出来是 %h，应当是 %h", $realtime, pops, out_data, want);
                    errors++;
                end
            end
        end
    end

    // ── 激励：写入端在 wclk 的下降沿换值，读出端在 rclk 的下降沿换值 ──
    always @(negedge wclk) if (!wrst) begin
        if (!(in_valid && !in_ready)) begin         // 上一个还没被接收，就保持不变（valid / ready 的规矩）
            in_valid = (pushes < n) && (cdc_sim::rnd() % 100 < p_push);
            in_data  = WIDTH'(cdc_sim::rnd());
        end
    end
    always @(negedge rclk) if (!rrst) out_ready = (cdc_sim::rnd() % 100 < p_pop);

    initial begin
        void'($value$plusargs("tw=%f", tw));
        void'($value$plusargs("tr=%f", tr));
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("push=%d", p_push));
        void'($value$plusargs("pop=%d", p_pop));
        void'($value$plusargs("stop=%d", stop));
        nocount = $test$plusargs("nocount");
        cdc_sim::init();
    end

    initial begin
        wrst      = 1'b1;
        rrst      = 1'b1;
        in_valid  = 1'b0;
        in_data   = '0;
        out_ready = 1'b0;
        #1;
        repeat (6) @(posedge wclk);                 // 复位保持几个周期：两边同步器里的旧值都流干净
        repeat (6) @(posedge rclk);
        @(negedge wclk) wrst = 1'b0;
        @(negedge rclk) rrst = 1'b0;
        t_start = $realtime;
        if ($test$plusargs("halfrst")) begin
            wait (pushes >= 13);
            @(negedge wclk) wrst = 1'b1;
            in_valid = 1'b0;
            repeat (6) @(posedge wclk);
            model.delete();                         // 写入端从头来过：这时应当一个数据也没有了
            timing = 1'b0;
            @(negedge wclk) wrst = 1'b0;
        end
    end

    initial begin
        #2;
        fork
            wait (pops >= n || errors != 0);
            begin
                #(1000.0 * n * (tw + tr) / 10.0);
                $display("  超时：写入 %0d 个，读出 %0d 个", pushes, pops);
                errors++;
            end
        join_any
        repeat (4) @(posedge rclk);
        $display("wclk %0.1f ns，rclk %0.1f ns：写入 %0d 个，读出 %0d 个；最多同时存着 %0d 个，写入端等了 %0d 个周期", tw, tr, pushes, pops, peak, stalls);
        if (errors == 0) begin
            $display("平均每 %0.1f ns 送过去一个；从写进空的一边到另一边看见，%0.1f – %0.1f ns", ($realtime - t_start) / pops, lat_min, lat_max);
            $display("PASS  %s", NAME);
        end else begin
            $display("FAIL  %s：读出来的和写进去的对不上", NAME);
            $fatal(1, "跨时钟域出错");
        end
        $finish;
    end
endmodule
