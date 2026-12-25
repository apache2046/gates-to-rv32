// 断言菜谱，第二种写法：寄存器 + 立即断言。规矩和 recipes_sva.sv 里同名的一条完全相同。
// Icarus、Verilator、Yosys（形式验证）都认。做法只有一个：断言自己不会回头看，要用的都先存进寄存器。

// ══ 握手与应答 ══

module r_hold (input logic clk, rst, valid, ready);
    logic waiting;                              // 上一个周期举着 valid，却没有被收下
    always_ff @(posedge clk) begin
        if (!rst && waiting) assert (valid);
        waiting <= !rst && valid && !ready;
    end
endmodule

module r_stable (input logic clk, rst, valid, ready, input logic [3:0] data);
    logic       waiting;
    logic [3:0] data_q;                         // 上一个周期的 data
    always_ff @(posedge clk) begin
        if (!rst && waiting) assert (data == data_q);
        waiting <= !rst && valid && !ready;
        data_q  <= data;
    end
endmodule

module r_in_reset (input logic clk, rst, valid);
    logic rst_q;                                // 第一个复位沿之前寄存器还没有值，从第二个周期查起
    always_ff @(posedge clk) begin
        if (rst_q) assert (!valid);
        rst_q <= rst;
    end
endmodule

module r_reply (input logic clk, rst, req, ack);
    logic [2:0] due;                            // due[k]：有一个请求已经等了 k + 1 个周期
    always_ff @(posedge clk) begin
        if (!rst && due[2]) assert (ack);
        due <= rst ? 3'd0 : {ack ? 2'd0 : due[1:0], req};
    end
endmodule

module r_latency (input logic clk, rst, in_valid, out_valid);
    logic [2:0] pipe;                           // 和设计的流水线并排的一条影子
    always_ff @(posedge clk) begin
        if (!rst && pipe[2]) assert (out_valid);
        pipe <= rst ? 3'd0 : {pipe[1:0], in_valid};
    end
endmodule

module r_nofree (input logic clk, rst, req, ack);
    logic [3:0] owed;                           // 还欠几个应答
    always_ff @(posedge clk) begin
        if (!rst && ack) assert (owed != 4'd0);
        owed <= rst ? 4'd0 : owed + 4'(req) - 4'(ack && owed != 4'd0);
    end
endmodule

module r_id_free (input logic clk, rst, req, rsp, input logic [1:0] id, rid);
    logic [3:0] busy;                           // 每个编号一位：借出去了没有
    always_ff @(posedge clk) begin
        if (!rst && req) assert (!busy[id]);
        busy <= rst ? 4'd0 : (busy & ~(4'(rsp) << rid)) | (4'(req) << id);
    end
endmodule

// ══ 仲裁 ══

module r_one_grant (input logic clk, rst, input logic [3:0] gnt);
    always_ff @(posedge clk)
        if (!rst) assert ((gnt & (gnt - 4'd1)) == 4'd0);        // 去掉最低位的 1，就什么都不剩了
endmodule

module r_grant_req (input logic clk, rst, input logic [3:0] req, gnt);
    always_ff @(posedge clk)
        if (!rst) assert ((gnt & ~req) == 4'd0);
endmodule

module r_work (input logic clk, rst, input logic [3:0] req, gnt);
    always_ff @(posedge clk)
        if (!rst && req != 4'd0) assert (gnt != 4'd0);
endmodule

module r_lock (input logic clk, rst, lock, input logic [3:0] gnt);
    logic       lock_q;
    logic [3:0] gnt_q;
    always_ff @(posedge clk) begin
        if (!rst && lock_q) assert (gnt == gnt_q);
        lock_q <= !rst && lock;
        gnt_q  <= gnt;
    end
endmodule

// ══ 脉冲与时长 ══

module r_pulse (input logic clk, rst, done);
    logic done_q;
    always_ff @(posedge clk) begin
        if (!rst && done_q) assert (!done);
        done_q <= !rst && done;
    end
endmodule

module r_min_high (input logic clk, rst, cs);
    logic       cs_q;
    logic [1:0] left;                           // 还必须保持几个周期
    always_ff @(posedge clk) begin
        if (!rst && left != 2'd0) assert (cs);
        cs_q <= cs;
        if (rst || !cs)        left <= 2'd0;
        else if (!cs_q)        left <= 2'd2;    // 刚拉高：这个周期算第一个
        else if (left != 2'd0) left <= left - 2'd1;
    end
endmodule

module r_max_high (input logic clk, rst, busy);
    logic [2:0] run;                            // 已经连续几个周期了，数到 4 为止
    always_ff @(posedge clk) begin
        if (!rst && run == 3'd4) assert (!busy);
        if (rst || !busy)     run <= 3'd0;
        else if (run != 3'd4) run <= run + 3'd1;
    end
endmodule

module r_gap (input logic clk, rst, cs);
    logic cs_q, fell_q;                         // fell_q：上一个周期刚放下
    always_ff @(posedge clk) begin
        if (!rst && fell_q) assert (!cs);
        fell_q <= !rst && cs_q && !cs;
        cs_q   <= cs;
    end
endmodule

module r_period (input logic clk, rst, tick);
    logic       armed;                          // 已经来过一次，正在等下一次
    logic [1:0] n;                              // 等了几个周期
    always_ff @(posedge clk) begin
        if (!rst && armed) assert (tick == (n == 2'd3));
        armed <= !rst && (tick || (armed && n != 2'd3));
        n     <= tick ? 2'd0 : n + 2'd1;
    end
endmodule

// ══ 先后次序 ══

module r_busy_until (input logic clk, rst, start, busy, done);
    logic run;                                  // 启动过，还没有做完
    always_ff @(posedge clk) begin
        if (!rst && run) assert (busy);
        run <= !rst && (start || (run && busy && !done));
    end
endmodule

module r_burst (input logic clk, rst, start, cs, last);
    logic [3:0] age;                            // age[k]：有一次突发开始了 k + 1 个周期
    always_ff @(posedge clk) begin
        if (!rst && (start || age != 4'd0)) assert (cs);
        if (!rst && age[3] && cs)           assert (last);
        age <= (rst || !cs) ? 4'd0 : {age[2:0], start};
    end
endmodule

module r_apb (input logic clk, rst, psel, penable);
    logic setup;                                // 上一个周期只选中，还没有使能
    always_ff @(posedge clk) begin
        if (!rst && setup) assert (psel && penable);
        setup <= !rst && psel && !penable;
    end
endmodule

module r_raw (input logic clk, rst, we, input logic [1:0] waddr, raddr,
              input logic [3:0] wdata, rdata);
    logic       wrote, hit;                     // wrote：上一个周期写了；hit：再下一个周期读的正是那个地址
    logic [1:0] addr_q;
    logic [3:0] data_q, want;
    always_ff @(posedge clk) begin
        if (!rst && hit) assert (rdata == want);
        wrote  <= !rst && we;
        addr_q <= waddr;
        data_q <= wdata;
        hit    <= !rst && wrote && raddr == addr_q;
        want   <= data_q;
    end
endmodule

// ══ 数值 ══

module r_hold_reg (input logic clk, rst, en, input logic [3:0] q);
    logic       off;                            // 上一个周期没有使能
    logic [3:0] q_q;
    always_ff @(posedge clk) begin
        if (!rst && off) assert (q == q_q);
        off <= !rst && !en;
        q_q <= q;
    end
endmodule

module r_count (input logic clk, rst, en, input logic [3:0] cnt);
    logic       en_q;
    logic [3:0] cnt_q;
    always_ff @(posedge clk) begin
        if (!rst && en_q) assert (cnt == cnt_q + 4'd1);
        en_q  <= !rst && en;
        cnt_q <= cnt;
    end
endmodule

module r_gray (input logic clk, rst, input logic [3:0] g);
    logic       seen;                           // 上一个周期不在复位，g_q 才算数
    logic [3:0] g_q, diff;
    assign diff = g ^ g_q;
    always_ff @(posedge clk) begin
        if (!rst && seen) assert ((diff & (diff - 4'd1)) == 4'd0);
        seen <= !rst;
        g_q  <= g;
    end
endmodule

module r_range (input logic clk, rst, input logic [3:0] cnt);
    always_ff @(posedge clk)
        if (!rst) assert (cnt <= 4'd9);
endmodule

module r_nofull (input logic clk, rst, full, push);
    always_ff @(posedge clk)
        if (!rst) assert (!(full && push));
endmodule

// ══ 状态机 ══

module r_edge (input logic clk, rst, input logic [1:0] state);
    logic idle_q;
    always_ff @(posedge clk) begin
        if (!rst && idle_q) assert (state == 2'd0 || state == 2'd1);
        idle_q <= !rst && state == 2'd0;
    end
endmodule

module r_stuck (input logic clk, rst, input logic [1:0] state);
    logic [2:0] run;                            // 已经在 WAIT 里待了几个周期，数到 4 为止
    always_ff @(posedge clk) begin
        if (!rst && run == 3'd4) assert (state != 2'd1);
        if (rst || state != 2'd1) run <= 3'd0;
        else if (run != 3'd4)     run <= run + 3'd1;
    end
endmodule

module r_after_reset (input logic clk, rst, input logic [1:0] state);
    logic rst_q;
    always_ff @(posedge clk) begin
        if (rst_q && !rst) assert (state == 2'd0);
        rst_q <= rst;
    end
endmodule
