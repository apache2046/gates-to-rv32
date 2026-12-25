// AXI4-Lite 的规矩，写成电路（依据 IHI 0022 H.c 的 A3.2、A3.3 和 B1 章）。每条规矩一根线，被违反的那个周期为 1。
//
//   m_bad  Manager 违反了                 s_bad  Subordinate 违反了
//    [0] AW 没被收下就撤了或改了            [0] B 没被取走就撤了或改了
//    [1] W  没被收下就撤了或改了            [1] R 没被取走就撤了或改了
//    [2] AR 没被收下就撤了或改了            [2] B 来得太早：地址和数据还没有都收下
//                                           [3] R 来得太早：没有收下过对应的 AR
//                                           [4] 用了 AXI4-Lite 没有的响应码 EXOKAY（01）
//                                           [5] 该给的响应超过 LIMIT 个周期还没有来：丢了，或者在等不该等的东西
module axil_rules #(
    parameter int LIMIT = 16
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        awvalid,
    input  logic        awready,
    input  logic [31:0] awaddr,
    input  logic        wvalid,
    input  logic        wready,
    input  logic [31:0] wdata,
    input  logic [3:0]  wstrb,
    input  logic        bvalid,
    input  logic        bready,
    input  logic [1:0]  bresp,
    input  logic        arvalid,
    input  logic        arready,
    input  logic [31:0] araddr,
    input  logic        rvalid,
    input  logic        rready,
    input  logic [31:0] rdata,
    input  logic [1:0]  rresp,
    output logic [2:0]  m_bad,
    output logic [5:0]  s_bad
);
    // ── 等待期间不许变：记住上个周期的样子 ──
    logic        aw_wait, w_wait, b_wait, ar_wait, r_wait;
    logic [31:0] aw_was, ar_was;
    logic [35:0] w_was;
    logic [1:0]  b_was;
    logic [33:0] r_was;
    always_ff @(posedge clk) begin
        aw_wait <= !rst && awvalid && !awready;
        w_wait  <= !rst && wvalid  && !wready;
        b_wait  <= !rst && bvalid  && !bready;
        ar_wait <= !rst && arvalid && !arready;
        r_wait  <= !rst && rvalid  && !rready;
        aw_was  <= awaddr;
        w_was   <= {wdata, wstrb};
        b_was   <= bresp;
        ar_was  <= araddr;
        r_was   <= {rdata, rresp};
    end
    assign m_bad[0] = aw_wait && (!awvalid || awaddr != aw_was);
    assign m_bad[1] = w_wait  && (!wvalid  || {wdata, wstrb} != w_was);
    assign m_bad[2] = ar_wait && (!arvalid || araddr != ar_was);
    assign s_bad[0] = b_wait  && (!bvalid  || bresp != b_was);
    assign s_bad[1] = r_wait  && (!rvalid  || {rdata, rresp} != r_was);

    // ── 有几个地址、几份数据、几次读收下了，却还没有响应 ──
    logic [3:0] aw_owe, w_owe, ar_owe;
    always_ff @(posedge clk) begin
        if (rst) begin
            aw_owe <= 4'd0;
            w_owe  <= 4'd0;
            ar_owe <= 4'd0;
        end else begin
            aw_owe <= aw_owe + 4'(awvalid && awready) - 4'(bvalid && bready);
            w_owe  <= w_owe  + 4'(wvalid  && wready)  - 4'(bvalid && bready);
            ar_owe <= ar_owe + 4'(arvalid && arready) - 4'(rvalid && rready);
        end
    end
    assign s_bad[2] = bvalid && (aw_owe == 4'd0 || w_owe == 4'd0);
    assign s_bad[3] = rvalid && ar_owe == 4'd0;
    assign s_bad[4] = (bvalid && bresp == 2'b01) || (rvalid && rresp == 2'b01);

    // ── 欠着响应、又没有举 valid，已经多少个周期了 ──
    logic [7:0] b_late, r_late;
    always_ff @(posedge clk) begin
        b_late <= (rst || bvalid || aw_owe == 4'd0 || w_owe == 4'd0) ? 8'd0 : (b_late == 8'hff) ? b_late : b_late + 8'd1;
        r_late <= (rst || rvalid || ar_owe == 4'd0)                  ? 8'd0 : (r_late == 8'hff) ? r_late : r_late + 8'd1;
    end
    assign s_bad[5] = (b_late >= 8'(LIMIT)) || (r_late >= 8'(LIMIT));
endmodule
