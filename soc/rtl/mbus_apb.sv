// 桥：左边是 mbus 的一个从设备，右边是 APB 的主设备，带着 NP 个外设。
//
//   APB 的一次传输至少两个周期：SETUP（psel = 1，penable = 0），然后 ACCESS（penable = 1），直到外设给出 pready。
//   burst 被拆成一拍一次传输。没有外设认领的地址，回答 r_err，不碰任何外设。
//   paddr 原样带着最低两位：按字节排列寄存器的外设（串口）靠它知道读的是哪一个字节。
module mbus_apb #(
    parameter int                NP   = 2,
    parameter logic [NP*32-1:0]  BASE = {32'h1000_1000, 32'h1000_0000},   // 第 p 个外设认领 (地址 & MASK[p]) == BASE[p]
    parameter logic [NP*32-1:0]  MASK = {32'hffff_f000, 32'hffff_f000}    // 空着的一项写 BASE = 1、MASK = 0：谁也不会落进来
) (
    input  logic                clk,
    input  logic                rst,
    input  mbus_pkg::req_t      req,
    output mbus_pkg::rsp_t      rsp,
    // APB：除了 psel，全部外设共用
    output logic [NP-1:0]       psel,
    output logic                penable,
    output logic                pwrite,
    output logic [31:0]         paddr,
    output logic [31:0]         pwdata,
    output logic [3:0]          pstrb,
    input  logic [NP-1:0][31:0] prdata,
    input  logic [NP-1:0]       pready,
    input  logic [NP-1:0]       pslverr
);
    typedef enum logic [2:0] {IDLE, WDATA, SETUP, ACCESS, RESP} state_t;
    state_t      state;
    logic [7:0]  left;                               // 这一拍之后还有几拍
    logic [31:0] rdata;
    logic        err;

    // ── 译码：地址已经寄存过，所以 psel 在整个传输期间是稳的 ──
    logic [NP-1:0] hit;
    for (genvar p = 0; p < NP; p++) begin : g_hit
        assign hit[p] = (paddr & MASK[32*p +: 32]) == BASE[32*p +: 32];
    end
    assign psel    = (state == SETUP || state == ACCESS) ? hit : '0;
    assign penable = (state == ACCESS) && (hit != '0);     // 没有人认领时，总线上什么都不发生

    // 被选中的那个外设的回答；没有人被选中，就当作立刻出错
    logic        done, perr;
    logic [31:0] pdata;
    assign done = (hit == '0) || ((hit & pready) != '0);
    assign perr = (hit == '0) || ((hit & pslverr) != '0);
    always_comb begin
        pdata = 32'd0;
        for (int p = 0; p < NP; p++)
            if (hit[p]) pdata = pdata | prdata[p];
    end

    always_comb begin
        rsp         = '0;
        rsp.a_ready = (state == IDLE);
        rsp.w_ready = (state == WDATA);
        rsp.r_valid = (state == RESP);
        rsp.r_data  = rdata;
        rsp.r_err   = err;
        rsp.r_last  = pwrite || (left == 8'd0);
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= IDLE;
            paddr  <= 32'd0;
            pwrite <= 1'b0;
            pwdata <= 32'd0;
            pstrb  <= 4'd0;
            left   <= 8'd0;
            rdata  <= 32'd0;
            err    <= 1'b0;
        end else begin
            case (state)
                IDLE: if (req.a_valid) begin
                    paddr  <= req.a_addr;
                    pwrite <= req.a_write;
                    left   <= req.a_len;
                    pstrb  <= 4'd0;                  // 读的时候 pstrb 必须是 0
                    err    <= 1'b0;
                    if (req.a_write) state <= WDATA;
                    else             state <= SETUP;
                end
                WDATA: if (req.w_valid) begin
                    pwdata <= req.w_data;
                    pstrb  <= req.w_strb;
                    state  <= SETUP;
                end
                SETUP: state <= ACCESS;
                ACCESS: if (done) begin
                    rdata <= pdata;
                    err   <= pwrite ? (err || perr) : perr;       // 写只有一个响应：哪一拍错了都算错
                    if (pwrite && left != 8'd0) begin
                        paddr <= paddr + 32'd4;
                        left  <= left - 8'd1;
                        state <= WDATA;
                    end else begin
                        state <= RESP;
                    end
                end
                RESP: if (req.r_ready) begin
                    if (!pwrite && left != 8'd0) begin
                        paddr <= paddr + 32'd4;
                        left  <= left - 8'd1;
                        state <= SETUP;
                    end else begin
                        state <= IDLE;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end

    // 地址表的检查，和 mbus_xbar 里的一样。掩码是 0 的是空项
    for (genvar i = 0; i < NP; i++) begin : g_check
        for (genvar j = i + 1; j < NP; j++) begin : g_pair
            if (MASK[32*i +: 32] != 32'd0 && MASK[32*j +: 32] != 32'd0
                && ((BASE[32*i +: 32] ^ BASE[32*j +: 32]) & MASK[32*i +: 32] & MASK[32*j +: 32]) == 32'd0) begin : g_overlap
                $error("mbus_apb：第 %0d 项和第 %0d 项的地址范围重叠", i, j);
            end
        end
    end

    logic unused;                                    // 拍数由 left 数着，用不到 w_last
    assign unused = &{1'b0, req.w_last};
endmodule
