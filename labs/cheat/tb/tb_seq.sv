// 时序逻辑的例子：输入在时钟下降沿改，上升沿之后 1 ns 核对。每个设计旁边有一份用普通变量写的模型
`timescale 1ns/1ps
module tb_seq;
    logic clk = 1'b0;
    always #5 clk = ~clk;

    int errors = 0, checks = 0;
    task automatic check(input string what, input logic [63:0] got, input logic [63:0] want);
        checks++;
        if (got !== want) begin
            errors++;
            if (errors <= 10) $display("FAIL  %0t ns  %s：得到 %h，应当是 %h", $time, what, got, want);
        end
    endtask

    logic rst = 1'b1, en = 1'b0, load = 1'b0, up = 1'b0, down = 1'b0;
    logic bit_in = 1'b0, go = 1'b0, last = 1'b0;
    logic [7:0] d = 8'h00;

    // ── 触发器一家 ──
    logic [7:0] q_plain, q_en, q_rst, q_re;  int m_plain, m_en, m_rst, m_re;
    dff_plain  u_plain (.clk, .d, .q(q_plain));
    dff_en     u_en    (.clk, .en, .d, .q(q_en));
    dff_rst    u_rst   (.clk, .rst, .d, .q(q_rst));
    dff_rst_en u_re    (.clk, .rst, .en, .d, .q(q_re));

    // ── 计数器 ──
    logic [3:0] cnt; logic wrap; logic [7:0] ud; int m_cnt, m_ud;
    counter #(.MAX(9)) u_cnt (.clk, .rst, .en, .cnt, .wrap);
    updown  #(.W(8))   u_ud  (.clk, .rst, .load, .init(d), .up, .down, .cnt(ud));

    // ── 移位、延迟、边沿、流水级 ──
    logic [7:0] para; logic [7:0] dly; logic rise, fall; logic sv; logic [7:0] sd; int m_para;
    logic [7:0] hist [3]; int m_x, m_sv, m_sd;
    shiftreg #(.N(8))       u_sh  (.clk, .en, .serial(bit_in), .para);
    delay_n  #(.W(8), .N(3)) u_dly (.clk, .d, .q(dly));
    edges                   u_ed  (.clk, .rst, .x(bit_in), .rise, .fall);
    stage    #(.W(8))       u_st  (.clk, .rst, .in_valid(en), .in_data(d),
                                   .out_valid(sv), .out_data(sd));

    // ── 两种写法的状态机，要每一拍都一样 ──
    logic busy1, done1, busy2, done2; int m_state;                       // 0 空闲 1 运行 2 完成
    fsm1 u_f1 (.clk, .rst, .go, .last, .busy(busy1), .done(done1));
    fsm2 u_f2 (.clk, .rst, .go, .last, .busy(busy2), .done(done2));

    // ── 结构体、可选的寄存器、例化 ──
    pkt_pkg::pkt_t p_in, p_out, m_p; logic [7:0] peek, mr0, mr1; logic [15:0] tr_q; int m_mr;
    logic [15:0] tr_h [2];
    pkt_stage            u_pk (.clk, .in(p_in), .out(p_out), .peek);
    maybe_reg #(.PIPE(1'b0)) u_m0 (.clk, .d, .q(mr0));
    maybe_reg #(.PIPE(1'b1)) u_m1 (.clk, .d, .q(mr1));
    two_regs             u_tr (.clk, .d({d, ~d}), .q(tr_q));

    // ── 同一组寄存器，循环写在 always_ff 里面和外面 ──
    logic [3:0] ben = 4'd0; logic [3:0][7:0] bq0, bq1, m_b;
    bank_loop #(.N(4)) u_bl (.clk, .en(ben), .d, .q(bq0));
    bank_gen  #(.N(4)) u_bg (.clk, .en(ben), .d, .q(bq1));

    // ── tick：单独数间隔 ──
    logic tk; int gap = 0, ticks = 0;
    tick_gen #(.N(7)) u_tick (.clk, .rst, .tick(tk));

    int runs = 0, dones = 0, wraps = 0;
    initial begin
        repeat (3) @(negedge clk);
        for (int t = 0; t < 3000; t++) begin
            // 下降沿改输入
            rst    = (t < 2) || ($urandom_range(199) == 0);
            en     = 1'($urandom);  load = $urandom_range(9) == 0;
            up     = 1'($urandom);  down = 1'($urandom);
            bit_in = 1'($urandom);  go   = $urandom_range(3) == 0;  last = $urandom_range(5) == 0;
            d      = 8'($urandom);  ben = 4'($urandom);
            p_in   = pkt_pkg::pkt_t'(13'($urandom));
            #1;
            check("counter 的 wrap", wrap, en && m_cnt == 9 && t > 0);
            check("edges rise", rise, bit_in && m_x == 0 && t > 0 ? 1 : (t > 0 ? 0 : rise));
            check("edges fall", fall, !bit_in && m_x == 1 && t > 0 ? 1 : (t > 0 ? 0 : fall));
            check("maybe_reg 直通", mr0, d);
            wraps += int'(wrap);
            // 这一个上升沿之后，模型该是什么
            m_plain = int'(d);
            if (en) m_en = int'(d);
            m_rst = rst ? 255 : int'(d);
            m_re  = rst ? 0 : en ? int'(d) : m_re;
            m_cnt = rst ? 0 : en ? (m_cnt + 1) % 10 : m_cnt;
            m_ud  = rst ? 0 : load ? int'(d) : (up && !down) ? (m_ud + 1) % 256
                  : (down && !up) ? (m_ud + 255) % 256 : m_ud;
            if (en) m_para = (m_para * 2 + int'(bit_in)) % 256;
            hist[2] = hist[1]; hist[1] = hist[0]; hist[0] = d;
            m_x  = rst ? 0 : int'(bit_in);
            m_sv = rst ? 0 : int'(en);
            if (en) m_sd = int'(d);
            if (rst) m_state = 0;
            else case (m_state)
                0: if (go)   begin m_state = 1; runs++; end
                1: if (last) begin m_state = 2; dones++; end
                default: m_state = 0;
            endcase
            m_p = p_in; m_p.tag = 4'(int'(p_in.tag) + 1);
            m_mr = int'(d);
            for (int k = 0; k < 4; k++) if (ben[k]) m_b[k] = d;
            tr_h[1] = tr_h[0]; tr_h[0] = {d, ~d};
            @(posedge clk); #1;
            check("dff_plain",  q_plain, m_plain);
            check("dff_rst",    q_rst,   m_rst);
            check("dff_rst_en", q_re,    m_re);
            check("counter",    cnt,     m_cnt);
            check("updown",     ud,      m_ud);
            if (t > 20) begin                                             // 没有复位的，等它们都写过一遍再查
                check("dff_en",   q_en, m_en);
                check("shiftreg", para, m_para);
                check("stage 的数据", sv ? sd : 0, sv ? m_sd : 0);
                check("bank_loop", bq0, m_b);
                check("bank_gen", bq1, m_b);
            end
            if (t >= 2) check("delay_n", dly, hist[2]);
            if (t >= 1) check("two_regs", tr_q, tr_h[1]);
            check("stage 的 valid", sv, m_sv);
            check("fsm1 busy", busy1, m_state == 1);
            check("fsm1 done", done1, m_state == 2);
            check("fsm2 busy", busy2, m_state == 1);
            check("fsm2 done", done2, m_state == 2);
            check("pkt_stage", p_out, m_p);
            check("pkt_stage peek", peek, m_p.valid ? m_p.data : 0);
            check("maybe_reg 寄存", mr1, m_mr);
            @(negedge clk);
        end
        check("状态机真的跑起来了（次数）", runs > 100 && dones > 100, 1);
        check("计数器真的绕回过", wraps > 50, 1);

        // tick：复位之后每 7 拍恰好一个
        rst = 1'b1; @(negedge clk); rst = 1'b0;
        for (int t = 1; t <= 700; t++) begin
            @(posedge clk); #1;
            gap++;
            if (tk) begin
                if (ticks > 0) check("tick 的间隔", gap, 7);
                ticks++; gap = 0;
            end
            @(negedge clk);
        end
        check("tick 的个数", ticks, 100);

        if (errors != 0) begin $display("FAIL  tb_seq：%0d 处不符", errors); $fatal(1); end
        $display("PASS  tb_seq：18 个时序逻辑的例子，3000 拍随机输入，核对 %0d 次", checks);
        $finish;
    end
endmodule
