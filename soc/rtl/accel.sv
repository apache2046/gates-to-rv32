// 矩阵加速器，0x1006_0000。对 P 个输入、M 行权重的每一对，算
//     sum[j][i] = 偏置[i] + Σ W[i][k] × X[j][k]        k = 0 … K−1，W、X 是 int8，偏置和 sum 是 int32
//   然后写 32 位的 sum，或者舍入成 int8 再写。数据它自己从内存里取，结果它自己写回去；处理器只管填寄存器。
//
//   0x00 CTRL    第 0 位 GO：写 1 开工；第 1 位 IE：做完就中断；第 2 位 RAW：写 32 位的和，不舍入
//   0x04 STATUS  第 0 位 BUSY；第 1 位 DONE：做完了，写 1 清掉；第 2 位 ERR：设置不合规矩，或者总线报错，写 1 清掉
//   0x08 X       输入从哪里开始：P 行，每行 K 个字节，中间没有空隙（4 的倍数）
//   0x0c W       权重从哪里开始：M 行，每行先是 4 个字节的偏置，再是 K 个字节的权重（4 的倍数）
//   0x10 OUT     结果写到哪里（一次 burst 的倍数：RAW 时 4N，否则 N）
//   0x14 STRIDE  相邻两个输入的结果隔几个字节（同样是一次 burst 的倍数）
//   0x18 K       一行几个数（4 的倍数，小于 4 × DEPTH）        0x1c M  几行权重        0x20 P  几个输入
//   0x24 SLOTS   第 7:0 位：权重的缓冲当几组用；第 15:8 位：输入的。组数 × 一行的字数（权重 K/4 + 1，输入 K/4）不能超过 DEPTH
//   0x28 SCALE   第 15:0 位：乘数；第 21:16 位：右移几位；第 31:24 位：零点
//   0x2c SHAPE   只读。第 7:0 位：N；第 31:16 位：DEPTH
//   0x40 – 0x4c  只读的计数器：这件活用了几个周期；其中送了几列；几个周期在等数据；几个周期在等结果送走
module accel #(
    parameter int N     = 8,                       // 阵列是 N × N：4 或 8
    parameter int DEPTH = 512                      // 每条缓冲 RAM 有几个字
) (
    input  logic        clk,
    input  logic        rst,
    // APB
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr,
    // mbus 主设备
    output mbus_pkg::req_t m_req,
    input  mbus_pkg::rsp_t m_rsp,
    output logic        irq
);
    localparam int LN = $clog2(N);
    localparam int AW = $clog2(DEPTH);

    // ───────────────────────── 寄存器 ─────────────────────────
    logic [31:0] x_addr, w_addr, o_addr, o_stride, scale;
    logic [15:0] k_bytes, m_rows, p_rows, slots;
    logic        ie, raw, busy, done, err;
    logic        wr, go_ask, go;
    logic [9:0]  a;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign a       = paddr[11:2];
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);

    // 不合规矩的设置不开工，直接报错：放着不管的话，要么永远做不完，要么在总线上犯规
    logic [31:0] unit;                             // 写回时一次 burst 有几个字节
    logic [17:0] w_need, x_need;                   // 这么多组，每条缓冲要几个字。乘法先算好存着，不拖慢 go
    logic        bad;
    always_ff @(posedge clk) begin
        w_need <= 18'(slots[7:0])  * 18'(k_bytes[AW+2:2] + 1'b1);
        x_need <= 18'(slots[15:8]) * 18'(k_bytes[AW+2:2]);
    end
    assign unit   = pwdata[2] ? 32'(4 * N) : 32'(N);
    assign bad    = k_bytes == '0 || k_bytes[1:0] != '0 || k_bytes[15:2] >= 14'(DEPTH) || m_rows == '0 || p_rows == '0
                 || x_addr[1:0] != '0 || w_addr[1:0] != '0 || slots[7:0] == '0 || slots[15:8] == '0
                 || ((o_addr | o_stride) & (unit - 32'd1)) != '0 || w_need > 18'(DEPTH) || x_need > 18'(DEPTH);
    assign go_ask = wr && a == 10'd0 && pwdata[0] && !busy;
    assign go     = go_ask && !bad;

    logic finish, bus_err;
    always_ff @(posedge clk) begin
        if (rst) begin
            {ie, raw, busy, done, err} <= '0;
            {x_addr, w_addr, o_addr, o_stride, scale} <= '0;
            {k_bytes, m_rows, p_rows} <= '0;
            slots <= 16'h0202;
        end else begin
            if (wr && !busy)
                case (a)
                    10'd2:   x_addr   <= pwdata;
                    10'd3:   w_addr   <= pwdata;
                    10'd4:   o_addr   <= pwdata;
                    10'd5:   o_stride <= pwdata;
                    10'd6:   k_bytes  <= pwdata[15:0];
                    10'd7:   m_rows   <= pwdata[15:0];
                    10'd8:   p_rows   <= pwdata[15:0];
                    10'd9:   slots    <= pwdata[15:0];
                    10'd10:  scale    <= pwdata;
                    default: ;
                endcase
            if (wr && a == 10'd0) ie <= pwdata[1];
            if (wr && a == 10'd1) begin
                if (pwdata[1]) done <= 1'b0;
                if (pwdata[2]) err  <= 1'b0;
            end
            if (go_ask) begin
                raw  <= pwdata[2];
                busy <= !bad;
                done <= bad;
                err  <= bad;
            end else if (finish) begin
                busy <= 1'b0;
                done <= 1'b1;
                err  <= bus_err;
            end
        end
    end
    assign irq = ie && done;

    // ───────────────────────── 三个部件：装载 → 喂数 → 阵列 → 收结果 ─────────────────────────
    logic [AW:0]   k_words;
    logic [15:0]   x_tiles, w_tiles;               // N 行一组，各有几组
    logic          resident;
    assign k_words  = k_bytes[AW+2:2];
    assign x_tiles  = (p_rows + 16'(N - 1)) >> LN;
    assign w_tiles  = (m_rows + 16'(N - 1)) >> LN;
    assign resident = w_tiles <= {8'd0, slots[7:0]};

    logic              x_free, w_free, x_have, w_have, x_we, w_we;
    logic [LN-1:0]     bank;
    logic [AW-1:0]     waddr, x_raddr, w_raddr;
    logic [31:0]       wdata, res;
    logic [1:0]        rbyte, op;
    logic [8*N-1:0]    x_col, w_col;
    logic              last, take, shift, out_busy, out_idle, active, step, wait_in, wait_out, load_err, out_err;
    logic [LN:0]       take_rows, take_cols;
    mbus_pkg::req_t    load_req, out_req;
    mbus_pkg::rsp_t    load_rsp, out_rsp;

    accel_load #(.N(N), .DEPTH(DEPTH)) u_load (
        .clk, .rst, .go, .x_addr, .w_addr, .k_words, .x_rows(p_rows), .w_rows(m_rows), .x_tiles, .w_tiles,
        .x_slots(slots[15:8]), .w_slots(slots[7:0]), .resident, .x_free, .w_free, .x_have, .w_have,
        .x_we, .w_we, .bank, .waddr, .wdata, .req(load_req), .rsp(load_rsp), .err(load_err)
    );
    accel_buf #(.N(N), .DEPTH(DEPTH)) u_xbuf (.clk, .we(x_we), .bank, .waddr, .wdata, .raddr(x_raddr), .rbyte, .q(x_col));
    accel_buf #(.N(N), .DEPTH(DEPTH)) u_wbuf (.clk, .we(w_we), .bank, .waddr, .wdata, .raddr(w_raddr), .rbyte, .q(w_col));
    accel_feed #(.N(N), .DEPTH(DEPTH)) u_feed (
        .clk, .rst, .go, .k_words, .x_rows(p_rows), .w_rows(m_rows), .x_tiles, .w_tiles,
        .x_slots(slots[15:8]), .w_slots(slots[7:0]), .resident, .x_have, .w_have, .x_free, .w_free,
        .x_raddr, .w_raddr, .rbyte, .op, .last, .out_busy, .take, .take_rows, .take_cols, .active, .step, .wait_in, .wait_out
    );
    accel_array #(.N(N)) u_array (.clk, .rst, .op, .last, .a(w_col), .b(x_col), .shift, .res);
    accel_out #(.N(N)) u_out (
        .clk, .rst, .go, .raw, .mult(scale[15:0]), .shift_by(scale[21:16]), .zero(scale[31:24]),
        .o_addr, .o_stride, .w_tiles, .take, .take_rows, .take_cols, .busy(out_busy), .shift, .res,
        .req(out_req), .rsp(out_rsp), .idle(out_idle), .err(out_err)
    );
    assign finish  = busy && !active && out_idle && !go;
    assign bus_err = load_err || out_err;

    // ── 读、写两个主设备合用一个总线口，用的就是 crossbar 里的那个门卫。写的优先：结果堵着，阵列就得停 ──
    logic [1:0]     owner, held;
    mbus_pkg::rsp_t to_owner;
    mbus_port #(.NM(2), .URGENT(2'b10)) u_port (
        .clk, .rst, .want({out_req.a_valid && !held[1], load_req.a_valid && !held[0]}), .m_req({out_req, load_req}),
        .owner, .held, .m_rsp(to_owner), .s_req(m_req), .s_rsp(m_rsp)
    );
    assign load_rsp = owner[0] ? to_owner : '0;
    assign out_rsp  = owner[1] ? to_owner : '0;

    // ───────────────────────── 周期账 ─────────────────────────
    logic [31:0] n_all, n_step, n_in, n_out;
    always_ff @(posedge clk) begin
        if (rst || go) begin
            {n_all, n_step, n_in, n_out} <= '0;
        end else if (busy) begin
            n_all  <= n_all  + 32'd1;
            n_step <= n_step + 32'(step);
            n_in   <= n_in   + 32'(wait_in);
            n_out  <= n_out  + 32'(wait_out);
        end
    end

    always_comb begin
        case (a)
            10'd0:   prdata = {29'd0, raw, ie, 1'b0};
            10'd1:   prdata = {29'd0, err, done, busy};
            10'd2:   prdata = x_addr;
            10'd3:   prdata = w_addr;
            10'd4:   prdata = o_addr;
            10'd5:   prdata = o_stride;
            10'd6:   prdata = {16'd0, k_bytes};
            10'd7:   prdata = {16'd0, m_rows};
            10'd8:   prdata = {16'd0, p_rows};
            10'd9:   prdata = {16'd0, slots};
            10'd10:  prdata = scale;
            10'd11:  prdata = {16'(DEPTH), 16'(N)};
            10'd16:  prdata = n_all;
            10'd17:  prdata = n_step;
            10'd18:  prdata = n_in;
            10'd19:  prdata = n_out;
            default: prdata = 32'd0;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:12], paddr[1:0], scale[23:22]};
endmodule
