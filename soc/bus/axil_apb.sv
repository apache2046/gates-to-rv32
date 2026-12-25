// 桥：左边是 AXI4-Lite 的 Subordinate，右边是 APB 的 Requester。
// 五个通道各收各的，写地址和写数据配成一对之后，或者来了一个读地址，就在 APB 上做一次传输。
module axil_apb (
    input  logic        clk,
    input  logic        rst,
    // AXI4-Lite
    input  logic        awvalid,
    output logic        awready,
    input  logic [31:0] awaddr,
    input  logic        wvalid,
    output logic        wready,
    input  logic [31:0] wdata,
    input  logic [3:0]  wstrb,
    output logic        bvalid,
    input  logic        bready,
    output logic [1:0]  bresp,
    input  logic        arvalid,
    output logic        arready,
    input  logic [31:0] araddr,
    output logic        rvalid,
    input  logic        rready,
    output logic [31:0] rdata,
    output logic [1:0]  rresp,
    // APB
    output logic        psel,
    output logic        penable,
    output logic        pwrite,
    output logic [31:0] paddr,
    output logic [31:0] pwdata,
    output logic [3:0]  pstrb,
    input  logic [31:0] prdata,
    input  logic        pready,
    input  logic        pslverr
);
    typedef enum logic [1:0] {IDLE, SETUP, ACCESS} state_t;
    state_t state;

    // ── 三个格子：收下的地址和数据放在里面，直到 APB 上的传输做完 ──
    logic        aw_full, w_full, ar_full;
    logic [31:0] aw_q, w_q, ar_q;
    logic [3:0]  strb_q;
    assign awready = !aw_full;
    assign wready  = !w_full;
    assign arready = !ar_full;

    // ── 挑下一件事：响应的位置空着，才能开始；读和写都等着，就轮流来 ──
    logic can_w, can_r, pick_w;
    assign can_w  = aw_full && w_full && !bvalid;
    assign can_r  = ar_full && !rvalid;
    assign pick_w = can_w && (!can_r || !pwrite);        // 上一次是写，这次就先读

    assign psel    = (state != IDLE);
    assign penable = (state == ACCESS);
    assign paddr   = pwrite ? aw_q : ar_q;
    assign pwdata  = w_q;
    assign pstrb   = pwrite ? strb_q : 4'd0;

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
            {aw_full, w_full, ar_full, bvalid, rvalid, pwrite} <= 6'd0;
            {bresp, rresp} <= 4'd0;
        end else begin
            if (awvalid && awready) begin aw_full <= 1'b1; aw_q <= awaddr; end
            if (wvalid  && wready)  begin w_full  <= 1'b1; w_q  <= wdata; strb_q <= wstrb; end
            if (arvalid && arready) begin ar_full <= 1'b1; ar_q <= araddr; end
            if (bvalid && bready) bvalid <= 1'b0;
            if (rvalid && rready) rvalid <= 1'b0;

            case (state)
                IDLE: if (can_w || can_r) begin
                    pwrite <= pick_w;
                    state  <= SETUP;
                end
                SETUP: state <= ACCESS;
                ACCESS: if (pready) begin
                    state <= IDLE;
                    if (pwrite) begin
                        aw_full <= 1'b0;
                        w_full  <= 1'b0;
                        bvalid  <= 1'b1;
                        bresp   <= {pslverr, 1'b0};      // 外设报错 → SLVERR（10）
                    end else begin
                        ar_full <= 1'b0;
                        rvalid  <= 1'b1;
                        rresp   <= {pslverr, 1'b0};
                        rdata   <= prdata;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
