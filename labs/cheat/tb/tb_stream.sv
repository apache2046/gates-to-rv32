// 握手一类的零件端口都一样，用同一个测试台：编译时加 -DDUT=skid（或 hs_reg、fifo）。
// 两端各自随机停顿，查三件事：数据不丢不乱、out_valid 给出之后没被收走不许变卦、不停顿时每拍一个
`timescale 1ns/1ps
`ifndef DUT
`define DUT skid
`endif
`define STR(x) `"x`"
module tb_stream;
    logic clk = 1'b0;
    always #5 clk = ~clk;

    logic        rst = 1'b1, in_valid = 1'b0, in_ready, out_valid, out_ready = 1'b0;
    logic [15:0] in_data = 16'd0, out_data;
    `DUT #(.W(16)) dut (.clk, .rst, .in_valid, .in_ready, .in_data,
                       .out_valid, .out_ready, .out_data);

    int          errors = 0, sent = 0, got = 0, g0 = 0;
    int          p_in = 50, p_out = 50;                     // 两端“愿意”的概率，百分比
    logic        took = 1'b0;                               // 上一个沿收下了 in_data
    logic        stuck = 1'b0;                              // 上一个沿 out 给出了却没人收
    logic [15:0] held = 16'd0;
    logic        r1, comb = 1'b0;                           // comb：in_ready 随 out_ready 当拍就变

    function automatic logic [15:0] item(input int n);      // 第 n 个数据是什么
        item = 16'(n * 7 + 3);
    endfunction

    task automatic fail(input string s);
        errors++;
        if (errors <= 5) $display("FAIL  %0t ns  %s", $time, s);
    endtask

    // ── 沿上看：这一拍两边各传成了没有 ──
    always @(posedge clk) if (!rst) begin
        if (stuck && (!out_valid || out_data !== held)) fail("out 给出了还没被收走，就变了");
        stuck <= out_valid && !out_ready;
        held  <= out_data;
        if (out_valid && out_ready) begin
            if (out_data !== item(got))
                fail($sformatf("第 %0d 个数据是 %h，应当是 %h", got, out_data, item(got)));
            got <= got + 1;
        end
        took <= in_valid && in_ready;
        if (in_valid && in_ready) sent <= sent + 1;
    end

    // ── 下降沿改输入：上一个数据没被收下，就不许换 ──
    always @(negedge clk) if (!rst) begin
        if (!in_valid || took) in_valid = $urandom_range(99) < p_in;
        in_data   = item(sent);
        out_ready = $urandom_range(99) < p_out;
        #1 r1 = in_ready;
        out_ready = ~out_ready;                             // 只动 out_ready，看 in_ready 跟不跟着变
        #1 if (in_ready !== r1) comb = 1'b1;
        out_ready = ~out_ready;
    end

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        wait (got >= 3000);                                 // 两端各有一半时间停顿
        p_in = 90; p_out = 20; wait (got >= 6000);          // 上游快、下游慢：总是满的
        p_in = 20; p_out = 90; wait (got >= 9000);          // 反过来：总是空的
        p_in = 100; p_out = 100;
        repeat (40) @(posedge clk);                         // 等里面存的东西走完
        #1 g0 = got;
        repeat (1000) @(posedge clk);
        #1;
        if (got - g0 != 1000) fail($sformatf("两边都不停顿，1000 拍却只传了 %0d 个", got - g0));
        if (errors != 0) begin $display("FAIL  %s：%0d 处不符", `STR(`DUT), errors); $fatal(1); end
        $write("PASS  %-6s  %0d 个数据不丢不乱；不停顿时 1000 拍传 %0d 个；", `STR(`DUT), got, got - g0);
        if (comb) $display("in_ready 随 out_ready 当拍就变");
        else      $display("in_ready 不受 out_ready 影响");
        $finish;
    end

    initial #2000000 begin $display("FAIL  %s：超时，只传了 %0d 个", `STR(`DUT), got); $fatal(1); end
endmodule
