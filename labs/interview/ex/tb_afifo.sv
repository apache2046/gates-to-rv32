// afifo 的测试台：三种快慢，每种先只写不读把它灌满，再随机地一边写一边读，和一个队列核对
`timescale 1ns/1ps
module tb_afifo;
    localparam int W = 8, DEPTH = 8;

    real          tw = 10.0, tr = 10.0;  // 两个时钟的周期（ns）
    logic         wclk = 1'b0, rclk = 1'b0, wrst = 1'b1, rrst = 1'b1, push = 1'b0, pop = 1'b0;
    logic [W-1:0] wdata = '0, rdata;
    logic         full, empty;
    logic [$clog2(DEPTH):0] rcount;

    afifo #(.W(W), .DEPTH(DEPTH)) dut (.*);

    always #(tw / 2) wclk = ~wclk;
    always #(tr / 2) rclk = ~rclk;

    // 参考模型：一个队列。写的一边在 wclk 的沿放，读的一边在 rclk 的沿取
    logic [W-1:0] q [$];
    int           errors = 0, wrote = 0, took = 0, peak = 0;
    task automatic bad(input string why);
        if (errors < 4) $display("  wclk %0.1f ns，rclk %0.1f ns，%0t ns：%s", tw, tr, $time, why);
        errors++;
    endtask

    always @(posedge wclk) if (!wrst && push && full !== 1'b1) begin
        if (q.size() == DEPTH) bad("已经存了 DEPTH 个，full 却不是 1：再写就会盖掉没读走的数据");
        else begin
            q.push_back(wdata);
            wrote++;
            if (q.size() > peak) peak = q.size();
        end
    end
    always @(posedge rclk) if (!rrst) begin
        if (rcount > q.size()) bad($sformatf("rcount = %0d，实际只存着 %0d 个", rcount, q.size()));
        if (empty !== 1'b1) begin
            if (q.size() == 0) bad("已经读完了，empty 却不是 1");
            else begin
                if (rdata !== q[0]) bad($sformatf("队首是 %h，rdata = %h", q[0], rdata));
                if (pop) begin
                    void'(q.pop_front());
                    took++;
                end
            end
        end
    end

    int p_push = 0, p_pop = 0;
    always @(negedge wclk) if (!wrst) begin
        push  <= ($urandom_range(99) < p_push);
        wdata <= W'($urandom);
    end
    always @(negedge rclk) if (!rrst) pop <= ($urandom_range(99) < p_pop);

    task automatic round(input real a, input real b, input real skew);
        tw = a;
        tr = b;
        wrst = 1'b1;
        rrst = 1'b1;
        push = 1'b0;
        pop  = 1'b0;
        p_push = 0;
        p_pop  = 0;
        #(skew) repeat (6) @(posedge wclk);
        repeat (6) @(posedge rclk);
        q = {};
        @(negedge wclk) wrst = 1'b0;
        @(negedge rclk) rrst = 1'b0;
        peak  = 0;
        wrote = 0;
        took  = 0;
        p_push = 100;                                // 只写不读：应当正好存进 DEPTH 个
        repeat (3 * DEPTH) @(posedge wclk);
        if (peak != DEPTH) bad($sformatf("不读的时候只存进了 %0d 个，应当是 %0d 个", peak, DEPTH));
        for (int k = 0; k < 6 && errors == 0; k++) begin
            p_push = (k % 3 == 0) ? 90 : (k % 3 == 1) ? 30 : 70;
            p_pop  = (k % 3 == 0) ? 30 : (k % 3 == 1) ? 90 : 70;
            repeat (400) @(posedge wclk);
            repeat (400) @(posedge rclk);
        end
        p_push = 0;                                  // 停止写，把剩下的都读出来
        p_pop  = 100;
        repeat (4 * DEPTH) @(posedge rclk);
        repeat (4 * DEPTH) @(posedge wclk);
        if (errors == 0 && (q.size() != 0 || empty !== 1'b1)) bad($sformatf("不再写了，读了很久还剩 %0d 个没有出来", q.size()));
        if (errors == 0) $display("      wclk %0.1f ns，rclk %0.1f ns：写入 %0d 个，读出 %0d 个", tw, tr, wrote, took);
    endtask

    initial begin
        $timeformat(-9, 1, "", 0);
        $dumpfile("build/afifo.vcd");
        $dumpvars(0, tb_afifo);
        round(10.0, 7.3, 0.4);
        if (errors == 0) round(7.3, 31.0, 1.1);
        if (errors == 0) round(31.0, 7.3, 2.7);
        if (errors != 0) begin
            $display("FAIL  afifo：%0d 处不对", errors);
            $fatal(1);
        end
        $display("PASS  afifo：三种快慢，数据一个不丢、一个不多、次序不乱");
        $finish;
    end
endmodule
