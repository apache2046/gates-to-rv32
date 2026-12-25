// 测试台用：盯着一个 AXI4 口（IHI 0022 H.c 第 A3、A5、A6 章里最常被违反的那些规矩）。违反了就说清楚是哪一条，然后停下。
`timescale 1ns/1ps
module axi_watch #(
    parameter int IDW = 2
) (
    input logic           clk,
    input logic           rst,
    input logic           awvalid,
    input logic           awready,
    input logic [IDW-1:0] awid,
    input logic [31:0]    awaddr,
    input logic [7:0]     awlen,
    input logic [2:0]     awsize,
    input logic [1:0]     awburst,
    input logic           wvalid,
    input logic           wready,
    input logic [31:0]    wdata,
    input logic [3:0]     wstrb,
    input logic           wlast,
    input logic           bvalid,
    input logic           bready,
    input logic [IDW-1:0] bid,
    input logic [1:0]     bresp,
    input logic           arvalid,
    input logic           arready,
    input logic [IDW-1:0] arid,
    input logic [31:0]    araddr,
    input logic [7:0]     arlen,
    input logic [2:0]     arsize,
    input logic [1:0]     arburst,
    input logic           rvalid,
    input logic           rready,
    input logic [IDW-1:0] rid,
    input logic [31:0]    rdata,
    input logic [1:0]     rresp,
    input logic           rlast
);
    task automatic bad(input string what);
        $display("FAIL  AXI4 口，%0d ns，%s", $time, what);
        $fatal(1, "违反了 AXI4 的规矩");
    endtask

    // ── 地址通道的内容合不合法 ──
    task automatic check_burst(input string ch, input logic [31:0] a, input logic [7:0] len, input logic [2:0] size, input logic [1:0] burst);
        logic [31:0] first, last;
        first = (a >> size) << size;
        last  = first + ((32'(len) + 32'd1) << size) - 32'd1;
        if (size > 3'd2)                                                      bad({ch, "：每拍的字节数比总线还宽"});
        if (burst == 2'b11)                                                   bad({ch, "：burst 类型 11 是保留的"});
        if (burst == 2'b01 && a[31:12] != last[31:12])                        bad({ch, "：burst 跨过了 4 KB 边界"});
        if (burst != 2'b01 && len > 8'd15)                                    bad({ch, "：只有 INCR 可以超过 16 拍"});
        if (burst == 2'b10 && !(len == 8'd1 || len == 8'd3 || len == 8'd7 || len == 8'd15)) bad({ch, "：WRAP 只能是 2、4、8、16 拍"});
        if (burst == 2'b10 && a != first)                                     bad({ch, "：WRAP 的起始地址没有按每拍的大小对齐"});
    endtask

    // ── 等待期间不许变 ──
    logic aw_w = 1'b0, w_w = 1'b0, b_w = 1'b0, ar_w = 1'b0, r_w = 1'b0;
    logic [IDW+44:0] aw_q, ar_q;
    logic [36:0]     w_q;
    logic [IDW+1:0]  b_q;
    logic [IDW+34:0] r_q;

    // ── 每个 ID 各排一队：还欠着哪些读 ──
    localparam int N = 1 << IDW;
    logic [7:0] len_q [0:N*16-1];
    int         head [0:N-1], tail [0:N-1], beat [0:N-1];
    int         w_beat = 0, aw_owe = 0, w_owe = 0;
    logic [7:0] aw_len [0:15];
    int         aw_head = 0, aw_tail = 0;
    initial for (int i = 0; i < N; i++) begin head[i] = 0; tail[i] = 0; beat[i] = 0; end

    always @(posedge clk) if (!rst) begin
        if (aw_w && (!awvalid || aw_q !== {awid, awaddr, awlen, awsize, awburst})) bad("AW 没被收下就撤了或者变了");
        if (w_w  && (!wvalid  || w_q  !== {wdata, wstrb, wlast}))                  bad("W 没被收下就撤了或者变了");
        if (b_w  && (!bvalid  || b_q  !== {bid, bresp}))                           bad("B 没被取走就撤了或者变了");
        if (ar_w && (!arvalid || ar_q !== {arid, araddr, arlen, arsize, arburst})) bad("AR 没被收下就撤了或者变了");
        if (r_w  && (!rvalid  || r_q  !== {rid, rdata, rresp, rlast}))             bad("R 没被取走就撤了或者变了");
        if (awvalid) check_burst("AW", awaddr, awlen, awsize, awburst);
        if (arvalid) check_burst("AR", araddr, arlen, arsize, arburst);

        // 读：每一拍都要对得上某个还没送完的请求，RLAST 恰好在最后一拍
        if (rvalid) begin
            if (head[rid] == tail[rid])                                       bad("R：没有这个 ID 的请求在等");
            else if (rlast !== (beat[rid] == int'(len_q[rid*16 + head[rid]%16]))) bad("RLAST 的位置不对");
        end
        if (rvalid && rready) begin
            if (rlast) begin head[rid] = head[rid] + 1; beat[rid] = 0; end
            else       beat[rid] = beat[rid] + 1;
        end
        if (arvalid && arready) begin
            len_q[arid*16 + tail[arid]%16] = arlen;
            tail[arid] = tail[arid] + 1;
        end

        // 写：WLAST 恰好在最后一拍；B 要等地址和最后一拍数据都收下
        if (bvalid && (aw_owe == 0 || w_owe == 0))                            bad("B 来得太早");
        if (bvalid && bready) begin aw_owe = aw_owe - 1; w_owe = w_owe - 1; end
        if (awvalid && awready) begin
            aw_len[aw_tail%16] = awlen; aw_tail = aw_tail + 1; aw_owe = aw_owe + 1;
        end
        if (wvalid && wready) begin
            if (aw_head < aw_tail && wlast !== (w_beat == int'(aw_len[aw_head%16]))) bad("WLAST 的位置不对");
            if (wlast) begin w_beat = 0; aw_head = aw_head + 1; w_owe = w_owe + 1; end
            else       w_beat = w_beat + 1;
        end
    end
    always @(posedge clk) begin
        aw_w <= !rst && awvalid && !awready;   aw_q <= {awid, awaddr, awlen, awsize, awburst};
        w_w  <= !rst && wvalid  && !wready;    w_q  <= {wdata, wstrb, wlast};
        b_w  <= !rst && bvalid  && !bready;    b_q  <= {bid, bresp};
        ar_w <= !rst && arvalid && !arready;   ar_q <= {arid, araddr, arlen, arsize, arburst};
        r_w  <= !rst && rvalid  && !rready;    r_q  <= {rid, rdata, rresp, rlast};
    end
endmodule
