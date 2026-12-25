// 断言菜谱，第一种写法：并发断言（SVA）。每条规矩一个模块，端口就是它要看的信号。
// 注释里的两段波形，每个字符是一个周期（多位的信号写成一个十六进制数字）：
//   好   这样走，不许有报告
//   坏   这样走，正好在 @ 后面那个周期报告一次（从 0 数）
// 前面有两行是大家共用的，放在宏里：每条断言都在 clk 的上升沿采样，复位期间不查
`define SVA default clocking @(posedge clk); endclocking default disable iff (rst);

// ══ 握手与应答 ══

// [hold] valid 举起来之后，没被收下就不许放下
//   好 valid=0111100110 ready=0000100010
//   坏 valid=0111000000 ready=0000000000 @4
module s_hold (input logic clk, rst, valid, ready);
    `SVA
    assert property (valid && !ready |=> valid);
endmodule

// [stable] 等着被收下的时候，数据不许变
//   好 valid=0111100110 ready=0000100010 data=0aaaa00bb0
//   坏 valid=0111100000 ready=0000100000 data=0aabb00000 @3
module s_stable (input logic clk, rst, valid, ready, input logic [3:0] data);
    `SVA
    assert property (valid && !ready |=> $stable(data));
endmodule

// [in_reset] 复位期间 valid 必须是 0
//   好 rst=1110000000 valid=0000111000
//   坏 rst=1110000000 valid=0010000000 @2
module s_in_reset (input logic clk, rst, valid);
    `SVA
    assert property (disable iff (1'b0) rst |=> !valid);
endmodule

// [reply] 请求之后，1 到 3 个周期之内要有应答
//   好 req=0100010000 ack=0001001000
//   坏 req=0100000000 ack=0000001000 @4
module s_reply (input logic clk, rst, req, ack);
    `SVA
    assert property (req |-> ##[1:3] ack);
endmodule

// [latency] 进来一个，正好 3 个周期之后出去
//   好 in_valid=0101100000 out_valid=0000101100
//   坏 in_valid=0100000000 out_valid=0000010000 @4
module s_latency (input logic clk, rst, in_valid, out_valid);
    `SVA
    assert property (in_valid |-> ##3 out_valid);
endmodule

// [nofree] 没有请求，就不许有应答
//   好 req=0110000000 ack=0001100000
//   坏 req=0100000000 ack=0010100000 @4
module s_nofree (input logic clk, rst, req, ack);
    `SVA
    logic [3:0] owed;                           // 还欠几个应答：次数要自己数，SVA 不会替你记
    always_ff @(posedge clk) owed <= rst ? 4'd0 : owed + 4'(req) - 4'(ack && owed != 4'd0);
    assert property (ack |-> owed != 4'd0);
endmodule

// [id_free] 同一个编号，回来之前不许再用
//   好 req=0111000000 id=0121000000 rsp=0010000000 rid=0010000000
//   坏 req=0101000000 id=0101000000 rsp=0000100000 rid=0000100000 @3
module s_id_free (input logic clk, rst, req, rsp, input logic [1:0] id, rid);
    `SVA
    logic [3:0] busy;                           // 每个编号一位：借出去了没有
    always_ff @(posedge clk) busy <= rst ? 4'd0 : (busy & ~(4'(rsp) << rid)) | (4'(req) << id);
    assert property (req |-> !busy[id]);
endmodule

// ══ 仲裁 ══

// [one_grant] 同一个周期最多授权给一家
//   好 gnt=0124800100
//   坏 gnt=0103000000 @3
module s_one_grant (input logic clk, rst, input logic [3:0] gnt);
    `SVA
    assert property ($onehot0(gnt));
endmodule

// [grant_req] 没有提请求的，不许得到授权
//   好 req=0337700000 gnt=0112400000
//   坏 req=0330000000 gnt=0140000000 @2
module s_grant_req (input logic clk, rst, input logic [3:0] req, gnt);
    `SVA
    assert property ((gnt & ~req) == 4'd0);
endmodule

// [work] 有人请求，当拍就要有人得到授权
//   好 req=0330100000 gnt=0120100000
//   坏 req=0330000000 gnt=0100000000 @2
module s_work (input logic clk, rst, input logic [3:0] req, gnt);
    `SVA
    assert property (req != 4'd0 |-> gnt != 4'd0);
endmodule

// [lock] 上了锁，授权就不许换人
//   好 lock=0110000000 gnt=0111200000
//   坏 lock=0110000000 gnt=0112000000 @3
module s_lock (input logic clk, rst, lock, input logic [3:0] gnt);
    `SVA
    assert property (lock |=> $stable(gnt));
endmodule

// ══ 脉冲与时长 ══

// [pulse] 脉冲只有一个周期宽
//   好 done=0100100000
//   坏 done=0110000000 @2
module s_pulse (input logic clk, rst, done);
    `SVA
    assert property (done |=> !done);
endmodule

// [min_high] 一旦拉高，至少保持 3 个周期
//   好 cs=0111100111
//   坏 cs=0110000000 @3
module s_min_high (input logic clk, rst, cs);
    `SVA
    assert property ($rose(cs) |-> cs[*3]);
endmodule

// [max_high] 最多连续 4 个周期
//   好 busy=0111100110
//   坏 busy=0111110000 @5
module s_max_high (input logic clk, rst, busy);
    `SVA
    assert property (not (busy[*5]));
endmodule

// [gap] 放下之后，至少隔 2 个周期才能再拉高
//   好 cs=0110011000
//   坏 cs=0110110000 @4
module s_gap (input logic clk, rst, cs);
    `SVA
    assert property ($fell(cs) |-> !cs[*2]);
endmodule

// [period] 不多不少，每 4 个周期来一次
//   好 tick=0100010001
//   坏 tick=0100100010 @4
module s_period (input logic clk, rst, tick);
    `SVA
    assert property (tick |=> !tick[*3] ##1 tick);
endmodule

// ══ 先后次序 ══

// [busy_until] 启动之后一直忙，直到做完；做完的那个周期也还算忙
//   好 start=0100000000 busy=0011110000 done=0000010000
//   坏 start=0100000000 busy=0011010000 done=0000010000 @4
module s_busy_until (input logic clk, rst, start, busy, done);
    `SVA
    assert property (start |=> busy until_with done);
endmodule

// [burst] 4 个周期之后收尾，整段时间片选不许放下
//   好 start=0100000000 cs=0111110000 last=0000010000
//   坏 start=0100000000 cs=0110110000 last=0000010000 @3
module s_burst (input logic clk, rst, start, cs, last);
    `SVA
    assert property (start |-> cs throughout (##4 last));
endmodule

// [apb] 先选中，下一个周期才使能（APB 的 setup 和 access）
//   好 psel=0111101100 penable=0011100100
//   坏 psel=0111000000 penable=0001000000 @2
module s_apb (input logic clk, rst, psel, penable);
    `SVA
    assert property (psel && !penable |=> psel && penable);
endmodule

// [raw] 刚写进去的，下一个周期读同一个地址，要读得到
//   好 we=0100000000 waddr=0200000000 wdata=0a00000000 raddr=0020000000 rdata=000a000000
//   坏 we=0100000000 waddr=0200000000 wdata=0a00000000 raddr=0020000000 rdata=0005000000 @3
module s_raw (input logic clk, rst, we, input logic [1:0] waddr, raddr,
              input logic [3:0] wdata, rdata);
    `SVA
    assert property (we ##1 raddr == $past(waddr) |=> rdata == $past(wdata, 2));
endmodule

// ══ 数值 ══

// [hold_reg] 没有使能，寄存器就不许变
//   好 en=0100010000 q=0011115555
//   坏 en=0100000000 q=0011122222 @5
module s_hold_reg (input logic clk, rst, en, input logic [3:0] q);
    `SVA
    assert property (!en |=> $stable(q));
endmodule

// [count] 使能一次，加一
//   好 en=0110100000 cnt=0012233333
//   坏 en=0110000000 cnt=0011111111 @3
module s_count (input logic clk, rst, en, input logic [3:0] cnt);
    `SVA
    assert property (en |=> cnt == $past(cnt) + 4'd1);
endmodule

// [gray] 相邻两个周期最多变一位（要跨时钟域的计数）
//   好 g=0132200000
//   坏 g=0111222000 @4
module s_gray (input logic clk, rst, input logic [3:0] g);
    `SVA
    assert property (1'b1 |=> $onehot0(g ^ $past(g)));
endmodule

// [range] 永远不超过 9
//   好 cnt=0789012000
//   坏 cnt=0789a00000 @4
module s_range (input logic clk, rst, input logic [3:0] cnt);
    `SVA
    assert property (cnt <= 4'd9);
endmodule

// [nofull] 满了就不许再写
//   好 full=0011100000 push=0100010000
//   坏 full=0011100000 push=0101000000 @3
module s_nofull (input logic clk, rst, full, push);
    `SVA
    assert property (!(full && push));
endmodule

// ══ 状态机 ══

// [edge] 只走状态图上画了的边：IDLE（0）只能留在原地，或者去 RUN（1）
//   好 state=0011220000
//   坏 state=0022000000 @2
module s_edge (input logic clk, rst, input logic [1:0] state);
    `SVA
    assert property (state == 2'd0 |=> state == 2'd0 || state == 2'd1);
endmodule

// [stuck] 不许停在 WAIT（1）里出不来：最多 4 个周期
//   好 state=0111100000
//   坏 state=0111110000 @5
module s_stuck (input logic clk, rst, input logic [1:0] state);
    `SVA
    assert property (state == 2'd1 |-> ##[1:4] state != 2'd1);
endmodule

// [after_reset] 复位松开之后的第一个周期，状态机在 IDLE（0）
//   好 rst=1110000000 state=0000112200
//   坏 rst=1110000000 state=0001100000 @3
module s_after_reset (input logic clk, rst, input logic [1:0] state);
    `SVA
    assert property (disable iff (1'b0) $fell(rst) |-> state == 2'd0);
endmodule
