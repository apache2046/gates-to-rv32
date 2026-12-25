// 练习 timer 的测试台：九种 N 同时测，每种都报告 busy 高了几个周期
`timescale 1ns/1ps
module tb_timer;
    localparam int KINDS = 9;
    function automatic int pick(input int i);
        case (i)
            0: pick = 1;
            1: pick = 2;
            2: pick = 3;
            3: pick = 4;
            4: pick = 7;
            5: pick = 8;
            6: pick = 10;
            7: pick = 16;
            default: pick = 1000;
        endcase
    endfunction

    logic             clk = 1'b0, rst = 1'b1, start = 1'b0;
    logic [KINDS-1:0] busy, done;
    int               high [KINDS], dones [KINDS], last [KINDS], runs [KINDS];
    int               bad = 0;

    for (genvar k = 0; k < KINDS; k++) begin : g_n
        timer #(.N(pick(k))) dut (.clk, .rst, .start, .busy(busy[k]), .done(done[k]));
    end

    always #5 clk = ~clk;

    // 量一次：从 start 之后数到 busy 落下。中途再给几次 start，应当不理
    task automatic shot(input int noise);
        for (int k = 0; k < KINDS; k++) begin
            high[k] = 0; dones[k] = 0; last[k] = 0;
        end
        @(negedge clk) start = 1'b1;
        for (int t = 0; t < 1010; t++) begin
            @(posedge clk);
            #1;
            for (int k = 0; k < KINDS; k++) begin
                if (t < pick(k) + 4) begin                       // 只看第一段，后面的归 noise 管
                    if (busy[k]) high[k]++;
                    if (done[k]) begin
                        dones[k]++;
                        last[k] = high[k];
                    end
                end
            end
            @(negedge clk) start = (noise != 0) && (t == 0);     // 忙的第一个周期里又来一个 start
        end
        for (int k = 0; k < KINDS; k++) begin
            // N = 1 的时候，那个多出来的 start 正好落在唯一的忙周期里，同样不理
            if (high[k] == pick(k) && dones[k] == 1 && last[k] == pick(k)) runs[k]++;
            else begin
                bad++;
                $display("  N = %0d：busy 高了 %0d 个周期，done 来了 %0d 次", pick(k), high[k], dones[k]);
                if (high[k] == pick(k) && dones[k] == 1) $display("        done 没有落在最后一个忙周期里");
                if (noise != 0) $display("        （这一次在忙的时候又来了一个 start，应当不理它）");
            end
        end
    endtask

    initial begin
        for (int k = 0; k < KINDS; k++) runs[k] = 0;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        repeat (3) @(negedge clk);
        if (busy !== '0 || done !== '0) $fatal(1, "FAIL  timer：复位之后 busy = %b，done = %b，应当全是 0", busy, done);
        shot(0);
        if (bad == 0) shot(1);
        if (bad != 0) $fatal(1, "FAIL  timer：%0d 种 N 里有 %0d 种不对", KINDS, bad);
        $display("PASS  timer：N = 1、2、3、4、7、8、10、16、1000 都对");
        $finish;
    end
endmodule
