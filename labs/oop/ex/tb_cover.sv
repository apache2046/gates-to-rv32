// 练习 cover 的 testbench：喂进去的每一步都事先算好了覆盖率应当是多少。
module tb_cover;
    import cover_pkg::*;
    arb_cov c;
    int     step = 0;

    task automatic go(input bit [1:0] req, gnt, input int want);    // want：覆盖率 × 100
        int got;
        c.sample(req, gnt);
        step++;
        got = int'(c.pct() * 100.0);
        if (got < want - 1 || got > want + 1) begin
            $display("FAIL  cover：第 %0d 步（req=%b gnt=%b）之后应为 %0d.%02d%%，得到 %0d.%02d%%",
                     step, req, gnt, want / 100, want % 100, got / 100, got % 100);
            $fatal(1, "没有通过");
        end
    endtask

    initial begin
        c = new;
        go(2'b00, 2'b00,  833);                  // cp_req 1/4，其余 0：平均 8.33
        go(2'b01, 2'b01, 1667);                  // cp_req 2/4
        go(2'b01, 2'b01, 1667);                  // 没有新东西
        go(2'b10, 2'b10, 4167);                  // cp_req 3/4，cp_turn 01=>10
        go(2'b11, 2'b10, 6667);                  // cp_req 4/4，cp_win 的 10
        go(2'b00, 2'b00, 6667);                  // 中间歇了一个周期
        go(2'b01, 2'b01, 6667);                  // 10 到 00 再到 01，不算轮换
        go(2'b11, 2'b01, 8333);                  // cp_win 的 01
        go(2'b11, 2'b10, 8333);                  // 01=>10 已经有了
        go(2'b11, 2'b01, 10000);                 // 10=>01
        $display("PASS  cover");
        $finish;
    end
endmodule
