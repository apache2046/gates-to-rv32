// 断言菜谱：十二条最常见的规矩，每条写两遍。
//   s…  并发断言（SVA），一句话，Verilator 和商业仿真器能用
//   r…  寄存器 + 立即断言，Icarus、Verilator、Yosys 都能用；Yosys 里把 else 那一段去掉
// 两种写法各有一排计数器，违反一次加一。测试台用随机信号逐个周期核对：两排必须永远相等。
module recipes (
    input logic       clk,
    input logic       rst,
    input logic       req, ack,
    input logic       valid, ready,
    input logic [3:0] data,
    input logic [3:0] ask, gnt,
    input logic       full, push,
    input logic       en,
    input logic [3:0] q,
    input logic       start, busy, done,
    input logic       irq,
    input logic       in_v, out_v,
    input logic [3:0] in_d,
    input logic [7:0] out_d,
    input logic [1:0] state
);
    localparam logic [1:0] IDLE = 2'd0, RUN = 2'd1, STOP = 2'd2;
    int ns [1:12], nr [1:12];
    initial for (int i = 1; i <= 12; i++) begin ns[i] = 0; nr[i] = 0; end

    default clocking @(posedge clk); endclocking
    default disable iff (rst);

    // 1 每个请求在 4 个周期之内得到应答
    s1: assert property ($rose(req) |-> ##[1:4] ack) else ns[1]++;
    logic req1; logic [3:0] due;            // due[k]：有一个请求已经等了 k + 1 个周期
    always @(posedge clk) begin
        if (!rst) r1: assert (!due[3] || ack) else nr[1]++;
        req1 <= req;
        due  <= rst ? 4'd0 : {ack ? 3'd0 : due[2:0], req && !req1};
    end

    // 2 没有应答之前，请求不许撤
    s2: assert property (req && !ack |=> req) else ns[2]++;
    logic wait2;
    always @(posedge clk) begin
        if (!rst) r2: assert (!wait2 || req) else nr[2]++;
        wait2 <= !rst && req && !ack;
    end

    // 3 等待期间，数据不许变
    s3: assert property (valid && !ready |=> $stable(data)) else ns[3]++;
    logic wait3; logic [3:0] data3;
    always @(posedge clk) begin
        if (!rst) r3: assert (!wait3 || data == data3) else nr[3]++;
        wait3 <= !rst && valid && !ready;
        data3 <= data;
    end

    // 4 没有提请求的，不许给它授权
    s4: assert property ((gnt & ~ask) == 4'd0) else ns[4]++;
    always @(posedge clk) if (!rst) r4: assert ((gnt & ~ask) == 4'd0) else nr[4]++;

    // 5 同时最多授权给一个
    s5: assert property ($onehot0(gnt)) else ns[5]++;
    always @(posedge clk) if (!rst) r5: assert ((gnt & (gnt - 4'd1)) == 4'd0) else nr[5]++;

    // 6 满了就不许再写
    s6: assert property (!(full && push)) else ns[6]++;
    always @(posedge clk) if (!rst) r6: assert (!(full && push)) else nr[6]++;

    // 7 没有使能，寄存器就不许变
    s7: assert property (!en |=> $stable(q)) else ns[7]++;
    logic off7; logic [3:0] q7;
    always @(posedge clk) begin
        if (!rst) r7: assert (!off7 || q == q7) else nr[7]++;
        off7 <= !rst && !en;
        q7   <= q;
    end

    // 8 启动之后一直忙，直到做完
    s8: assert property (start |=> busy until done) else ns[8]++;
    logic run8;
    always @(posedge clk) begin
        if (!rst) r8: assert (!run8 || busy || done) else nr[8]++;
        run8 <= !rst && (start || (run8 && busy && !done));
    end

    // 9 中断脉冲只有一个周期宽
    s9: assert property ($rose(irq) |=> !irq) else ns[9]++;
    logic irq9, rose9;
    always @(posedge clk) begin
        if (!rst) r9: assert (!rose9 || !irq) else nr[9]++;
        irq9  <= irq;
        rose9 <= !rst && irq && !irq9;
    end

    // 10 三级流水：进来一个，正好 3 个周期之后出去，是它的平方
    s10: assert property (in_v |-> ##3 out_v && out_d == $past(in_d, 3) * $past(in_d, 3))
        else ns[10]++;
    logic [2:0] v10; logic [3:0] d10 [3];
    always @(posedge clk) begin
        if (!rst) r10: assert (!v10[2] || (out_v && out_d == d10[2] * d10[2])) else nr[10]++;
        v10    <= rst ? 3'd0 : {v10[1:0], in_v};
        d10[0] <= in_d;
        d10[1] <= d10[0];
        d10[2] <= d10[1];
    end

    // 11 状态机只走图上画了的边：IDLE 只能留在原地或者去 RUN
    s11: assert property (state == IDLE |=> state == IDLE || state == RUN) else ns[11]++;
    logic idle11;
    always @(posedge clk) begin
        if (!rst) r11: assert (!idle11 || state == IDLE || state == RUN) else nr[11]++;
        idle11 <= !rst && state == IDLE;
    end

    // 12 复位松开之后的第一个周期，状态机在 IDLE
    s12: assert property (disable iff (1'b0) $fell(rst) |-> state == IDLE) else ns[12]++;
    logic rst12;
    always @(posedge clk) begin
        r12: assert (!(rst12 && !rst) || state == IDLE) else nr[12]++;
        rst12 <= rst;
    end
endmodule
