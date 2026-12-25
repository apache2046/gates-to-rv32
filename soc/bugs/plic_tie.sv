// PLIC：外设的中断控制器。最多 31 个中断源，从里面挑优先级最高的一个，通过一根线告诉处理器。
//   0x000000 + 4×n  n 号源的优先级，0 – 7；0 = 永远不中断
//   0x001000        pending：n 号位为 1，n 号源在等着处理
//   0x002000        enable：n 号位为 1，允许 n 号源
//   0x200000        threshold：优先级不高于它的，不打扰处理器
//   0x200004        读 = claim：拿走该处理的那个源的编号（0 = 没有）；写编号 = complete：处理完了
// 寄存器都是 32 位的，用 lw / sw 访问；窄的写不起作用。0 号源不存在。
module plic #(
    parameter int N = 32                         // 中断源的个数加 1，不超过 32
) (
    input  logic         clk,
    input  logic         rst,
    // APB
    input  logic         psel,
    input  logic         penable,
    input  logic         pwrite,
    input  logic [31:0]  paddr,
    input  logic [31:0]  pwdata,
    input  logic [3:0]   pstrb,
    output logic [31:0]  prdata,
    output logic         pready,
    output logic         pslverr,
    // 中断
    input  logic [N-1:0] src,                    // 第 0 位不用；高电平 = 有事
    output logic         irq
);
    logic [N-1:0][2:0] prio;
    logic [N-1:0]      enable, pending, busy;     // busy：已经被 claim，还没有 complete
    logic [2:0]        threshold;

    logic        rd, wr;
    logic [19:0] word;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign word    = paddr[21:2];
    assign rd      = psel && penable && !pwrite;
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);

    // ── 从小到大扫一遍，优先级更高的才换掉手里的；一样高时，编号小的留下 ──
    // 三十来级比较器很长，结果寄存一级。两次 claim 之间至少隔着一次 APB 传输，来得及
    logic [4:0] best, best_q;
    logic [2:0] top, top_q;
    always_comb begin
        best = 5'd0;
        top  = 3'd0;
        for (int i = 1; i < N; i++)
            if (pending[i] && enable[i] && prio[i] != 3'd0 && prio[i] >= top) begin
                best = 5'(i);
                top  = prio[i];
            end
    end
    always_ff @(posedge clk) begin
        best_q <= rst ? 5'd0 : best;
        top_q  <= rst ? 3'd0 : top;
        irq    <= !rst && (top > threshold);
    end

    // ── claim：取走编号，这个源的 pending 清掉，记成“正在处理”；complete：可以再来了 ──
    logic         claim, complete;
    logic [N-1:0] claimed, completed;
    assign claim    = rd && (word == 20'h80001);
    assign complete = wr && (word == 20'h80001) && (pwdata < 32'(N));
    always_comb begin
        claimed   = '0;
        completed = '0;
        for (int i = 1; i < N; i++) begin
            claimed[i]   = claim && (best_q == 5'(i)) && pending[i];
            completed[i] = complete && (pwdata[4:0] == 5'(i)) && enable[i];
        end
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            prio      <= '0;
            enable    <= '0;
            pending   <= '0;
            busy      <= '0;
            threshold <= 3'd0;
        end else begin
            // 外设的线举着，而且上一次已经处理完：记一次请求。记下来之后，线放下了也算数
            pending <= (pending | (src & ~busy)) & ~claimed;
            busy    <= (busy | claimed) & ~completed;
            pending[0] <= 1'b0;
            if (wr) begin
                if (word < 20'(N) && word != 20'd0) prio[word[4:0]] <= pwdata[2:0];
                if (word == 20'h00800)              enable    <= {pwdata[N-1:1], 1'b0};
                if (word == 20'h80000)              threshold <= pwdata[2:0];
            end
        end
    end

    always_comb begin
        prdata = 32'd0;
        if (word < 20'(N))          prdata = {29'd0, prio[word[4:0]]};
        else if (word == 20'h00400) prdata = 32'(pending);
        else if (word == 20'h00800) prdata = 32'(enable);
        else if (word == 20'h80000) prdata = {29'd0, threshold};
        else if (word == 20'h80001) prdata = {27'd0, best_q};
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:22], paddr[1:0], top_q, src[0]};
endmodule
