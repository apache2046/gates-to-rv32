// 测试台用的 AXI4 内存：能同时收下 DEPTH 个读请求，每个请求各等各的，等够了就把数据送出来。
//   LAT    AR 握手之后，第几个周期给出第一拍（和别的请求重叠着等，互不耽误）
//   SLOW   地址第 16 位为 1 的那一半再多等这么多个周期：模拟“有的快、有的慢”
//   次序：ID 相同的，先请求的先送；ID 不同的，谁先准备好谁先送
//   REFUSE 地址最高位为 1 时回答 DECERR
`timescale 1ns/1ps
module axi_mem #(
    parameter int WORDS = 4096,
    parameter int IDW   = 2,
    parameter int DEPTH = 8,
    parameter int LAT   = 4,
    parameter int SLOW  = 0
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           awvalid,
    output logic           awready,
    input  logic [IDW-1:0] awid,
    input  logic [31:0]    awaddr,
    input  logic [7:0]     awlen,
    input  logic [2:0]     awsize,
    input  logic [1:0]     awburst,
    input  logic           wvalid,
    output logic           wready,
    input  logic [31:0]    wdata,
    input  logic [3:0]     wstrb,
    input  logic           wlast,
    output logic           bvalid,
    input  logic           bready,
    output logic [IDW-1:0] bid,
    output logic [1:0]     bresp,
    input  logic           arvalid,
    output logic           arready,
    input  logic [IDW-1:0] arid,
    input  logic [31:0]    araddr,
    input  logic [7:0]     arlen,
    input  logic [2:0]     arsize,
    input  logic [1:0]     arburst,
    output logic           rvalid,
    input  logic           rready,
    output logic [IDW-1:0] rid,
    output logic [31:0]    rdata,
    output logic [1:0]     rresp,
    output logic           rlast
);
    logic [31:0] mem [0:WORDS-1];
    localparam int AW = $clog2(WORDS);

    // 一次 burst 里下一拍的地址：FIXED 不动；INCR 加上每拍的字节数；WRAP 到了边界就绕回去
    function automatic logic [31:0] step(input logic [31:0] a, input logic [7:0] len, input logic [2:0] size, input logic [1:0] burst);
        logic [31:0] inc, span;
        inc  = ((a >> size) + 32'd1) << size;
        span = ({24'd0, len} + 32'd1) << size;                      // 整个 burst 的字节数，WRAP 时是 2 的幂
        case (burst)
            2'b00:   step = a;
            2'b10:   step = (a & ~(span - 32'd1)) | (inc & (span - 32'd1));
            default: step = inc;
        endcase
    endfunction

    // ── 读：一张表，每行是一个还没有送完的请求 ──
    logic            q_on   [0:DEPTH-1];
    logic [IDW-1:0]  q_id   [0:DEPTH-1];
    logic [31:0]     q_addr [0:DEPTH-1];
    logic [7:0]      q_len  [0:DEPTH-1];
    logic [2:0]      q_size [0:DEPTH-1];
    logic [1:0]      q_type [0:DEPTH-1];
    int              q_due  [0:DEPTH-1];           // 到第几个周期才准备好
    int              q_no   [0:DEPTH-1];           // 第几个到的
    int              now = 0, arrived = 0;
    int              used;                         // 表里占着几行
    int              cur = -1;                     // 正在送哪一行；-1 = 没有
    logic [7:0]      left;

    always_comb begin
        used = 0;
        for (int i = 0; i < DEPTH; i++) if (q_on[i]) used++;
    end
    assign arready = (used < DEPTH) && !rst;

    int pick, slot;
    logic blocked;
    always @(posedge clk) begin
        now <= now + 1;
        if (rst) begin
            for (int i = 0; i < DEPTH; i++) q_on[i] = 1'b0;
            cur = -1; rvalid <= 1'b0; rlast <= 1'b0;
        end else begin
            // 这一拍被取走了：准备下一拍，或者这一行送完了
            if (rvalid && rready) begin
                rvalid <= 1'b0; rlast <= 1'b0;
                if (left == 8'd0) begin
                    q_on[cur] = 1'b0;
                    cur = -1;
                end else begin
                    left = left - 8'd1;
                    q_addr[cur] = step(q_addr[cur], q_len[cur], q_size[cur], q_type[cur]);
                end
            end
            // 空下来了：在准备好的行里挑最早到的；前面还有同一个 ID 的没送完，就不能挑它
            if (cur < 0) begin
                pick = -1;
                for (int i = 0; i < DEPTH; i++) begin
                    if (q_on[i] && now + 1 >= q_due[i]) begin
                        blocked = 1'b0;
                        for (int j = 0; j < DEPTH; j++)
                            if (q_on[j] && q_id[j] == q_id[i] && q_no[j] < q_no[i]) blocked = 1'b1;
                        if (!blocked && (pick < 0 || q_no[i] < q_no[pick])) pick = i;
                    end
                end
                if (pick >= 0) begin
                    cur  = pick;
                    left = q_len[pick];
                end
            end
            if (cur >= 0 && (!rvalid || rready)) begin
                rvalid <= 1'b1;
                rid    <= q_id[cur];
                rdata  <= q_addr[cur][31] ? 32'd0 : mem[q_addr[cur][AW+1:2]];
                rresp  <= q_addr[cur][31] ? 2'b11 : 2'b00;
                rlast  <= (left == 8'd0);
            end
            // 收下一个新请求，放进空行
            if (arvalid && arready) begin
                slot = -1;
                for (int i = 0; i < DEPTH; i++) if (!q_on[i] && slot < 0) slot = i;
                q_on[slot]   = 1'b1;
                q_id[slot]   = arid;
                q_addr[slot] = araddr;
                q_len[slot]  = arlen;
                q_size[slot] = arsize;
                q_type[slot] = arburst;
                q_due[slot]  = now + LAT + (araddr[16] ? SLOW : 0);
                q_no[slot]   = arrived;
                arrived      = arrived + 1;
            end
        end
    end

    // ── 写：一次一个。先收地址，再收数据，最后给响应 ──
    logic        w_busy = 1'b0;
    logic [31:0] w_addr;
    logic [7:0]  w_len;
    logic [2:0]  w_size;
    logic [1:0]  w_type;
    assign awready = !w_busy && !bvalid && !rst;
    assign wready  = w_busy;
    always @(posedge clk) begin
        if (rst) begin
            w_busy <= 1'b0; bvalid <= 1'b0;
        end else begin
            if (bvalid && bready) bvalid <= 1'b0;
            if (awvalid && awready) begin
                w_busy <= 1'b1;
                bid    <= awid;
                w_addr <= awaddr; w_len <= awlen; w_size <= awsize; w_type <= awburst;
            end
            if (wvalid && wready) begin
                if (!w_addr[31])
                    for (int i = 0; i < 4; i++)
                        if (wstrb[i]) mem[w_addr[AW+1:2]][8*i +: 8] <= wdata[8*i +: 8];
                w_addr <= step(w_addr, w_len, w_size, w_type);
                if (wlast) begin
                    w_busy <= 1'b0;
                    bvalid <= 1'b1;
                    bresp  <= w_addr[31] ? 2'b11 : 2'b00;
                end
            end
        end
    end
endmodule
