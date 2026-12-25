// 写错的版本：和正确的那一份只差一处
// 装载：把输入 X 和权重 W 一组一组地搬进两片缓冲。N 行是一组。它是一个只会读的 mbus 主设备。
//   缓冲当作“组”的 FIFO 来用，x_slots、w_slots 是各能放几组：1 = 用完才能装下一组；2 = 双缓冲，用着一组，装着另一组。
//   一层的权重全都放得下（w_slots 不小于总组数）时，只搬一遍，以后每批输入都用缓冲里现成的，这叫“权重常驻”。
//   X 的一行是 k_words 个字；W 的一行多一个字，偏置排在最前面。行与行之间没有空隙。
module accel_load #(
    parameter int N     = 8,
    parameter int DEPTH = 512
) (
    input  logic                     clk,
    input  logic                     rst,
    input  logic                     go,           // 开工。下面这些设置，干活期间都不变
    input  logic [31:0]              x_addr,
    input  logic [31:0]              w_addr,
    input  logic [$clog2(DEPTH):0]   k_words,
    input  logic [15:0]              x_rows,
    input  logic [15:0]              w_rows,
    input  logic [15:0]              x_tiles,      // ⌈x_rows / N⌉
    input  logic [15:0]              w_tiles,
    input  logic [7:0]               x_slots,
    input  logic [7:0]               w_slots,
    input  logic                     resident,     // 权重常驻
    // 喂数的那一边
    input  logic                     x_free,       // 一组 X 用完了，它的位置可以装别的
    input  logic                     w_free,
    output logic                     x_have,       // 接下来要用的那一组，已经在缓冲里了
    output logic                     w_have,
    // 写缓冲
    output logic                     x_we,
    output logic                     w_we,
    output logic [$clog2(N)-1:0]     bank,
    output logic [$clog2(DEPTH)-1:0] waddr,
    output logic [31:0]              wdata,
    // 总线
    output mbus_pkg::req_t           req,
    input  mbus_pkg::rsp_t           rsp,
    output logic                     err
);
    localparam int LN = $clog2(N);
    localparam int AW = $clog2(DEPTH);
    localparam int NW = LN + AW + 1;               // 一组最多几个字：N 行 × (DEPTH + 1) 个字，用这么多位装得下

    // ───────────────────────── 还要装什么，手里有几组 ─────────────────────────
    logic [15:0]   x_todo, w_todo;                 // 还没有装的行数（W：这一遍里的）
    logic [15:0]   passes;                         // W 还要从头装几遍
    logic [7:0]    x_count, w_count;               // 缓冲里有几组
    logic [15:0]   w_used;                         // 这批输入已经用过几组权重
    logic [31:0]   x_ptr, w_ptr;                   // 内存里下一个要读的字
    logic [AW-1:0] x_base, w_base;                 // 下一组放在缓冲的哪里
    logic [7:0]    x_slot, w_slot;

    assign x_have = (x_count != 8'd0);
    assign w_have = resident ? ({8'd0, w_count} > w_used) : (w_count != 8'd0);

    // 一组输入都没有时先装输入；不然权重用得快，先装权重
    logic x_want, w_want, pick_x;
    assign x_want = (x_todo != 16'd0) && (x_count <= x_slots);
    assign w_want = (passes != 16'd0) && (resident || w_count != w_slots);
    assign pick_x = x_want && (x_count == 8'd0 || !w_want);

    // ───────────────────────── 正在装的这一组 ─────────────────────────
    logic          busy, is_w, a_todo;             // a_todo：请求还没有被收下
    logic [NW-1:0] need;                           // 这一组还要向内存要几个字
    logic [LN:0]   rows, next_rows;                // 这一组有几行（最后一组可能不满）
    logic [AW:0]   words, next_words, col;         // 一行有几个字；正在收第几个
    logic [15:0]   todo;
    assign todo       = pick_x ? x_todo : w_todo;
    assign next_rows  = (todo >= 16'(N)) ? (LN+1)'(N) : todo[LN:0];
    assign next_words = pick_x ? k_words : k_words + 1'b1;

    // 这次要几个字：2 的幂，不超过 16，起点对齐到它的大小，也不超过还需要的
    logic [31:0] ptr;
    logic [4:0]  span;
    assign ptr = is_w ? w_ptr : x_ptr;
    always_comb begin
        if      (ptr[5:2] == 4'd0 && need >= NW'(16)) span = 5'd16;
        else if (ptr[4:2] == 3'd0 && need >= NW'(8))  span = 5'd8;
        else if (ptr[3:2] == 2'd0 && need >= NW'(4))  span = 5'd4;
        else if (ptr[2]   == 1'b0 && need >= NW'(2))  span = 5'd2;
        else                                          span = 5'd1;
    end

    logic got, finish;
    assign got    = rsp.r_valid && req.r_ready;
    assign finish = got && rsp.r_last && need == '0;           // 这一组的最后一个字
    always_comb begin
        req         = '0;
        req.a_valid = a_todo;
        req.a_addr  = ptr;
        req.a_len   = {3'd0, span - 5'd1};
        req.r_ready = busy && !a_todo;
    end

    assign x_we  = got && !is_w;
    assign w_we  = got && is_w;
    assign waddr = (is_w ? w_base : x_base) + col[AW-1:0];
    assign wdata = rsp.r_data;

    // 装完一组之后，下一组放哪里：到了最后一格，就绕回第一格
    logic x_wrap, w_wrap;
    assign x_wrap = (x_slot == x_slots - 8'd1);
    assign w_wrap = (w_slot == w_slots - 8'd1);

    always_ff @(posedge clk) begin
        if (rst) begin
            {busy, is_w, a_todo, err}          <= '0;
            {x_todo, w_todo, passes, w_used}   <= '0;
            {x_count, w_count, x_slot, w_slot} <= '0;
            {x_ptr, w_ptr, x_base, w_base}     <= '0;
            {need, rows, words, col, bank}     <= '0;
        end else if (go) begin
            {x_count, w_count, x_slot, w_slot} <= '0;
            {x_base, w_base, w_used}           <= '0;
            err    <= 1'b0;
            x_todo <= x_rows;
            w_todo <= w_rows;
            passes <= resident ? 16'd1 : x_tiles;
            x_ptr  <= x_addr;
            w_ptr  <= w_addr;
        end else begin
            // ── 闲着，而且有组可装：挑一组 ──
            if (!busy && (x_want || w_want)) begin
                busy   <= 1'b1;
                a_todo <= 1'b1;
                is_w   <= !pick_x;
                rows   <= next_rows;
                words  <= next_words;
                need   <= NW'(next_rows) * NW'(next_words);
                bank   <= '0;
                col    <= '0;
            end
            // ── 请求被收下 ──
            if (a_todo && rsp.a_ready) begin
                a_todo <= 1'b0;
                need   <= need - NW'(span);
                if (is_w) w_ptr <= w_ptr + {25'd0, span, 2'b00};
                else      x_ptr <= x_ptr + {25'd0, span, 2'b00};
            end
            // ── 收数据：一行装满，换下一条 RAM ──
            if (got) begin
                if (rsp.r_err) err <= 1'b1;
                if (col == words - 1'b1) begin
                    col  <= '0;
                    bank <= bank + 1'b1;
                end else begin
                    col  <= col + 1'b1;
                end
                if (rsp.r_last && need != '0) a_todo <= 1'b1;   // 还不够，接着要
            end
            // ── 这一组装完了 ──
            if (finish) begin
                busy <= 1'b0;
                if (is_w) begin
                    w_slot <= w_wrap ? '0 : w_slot + 8'd1;
                    w_base <= w_wrap ? '0 : w_base + words[AW-1:0];
                    w_todo <= w_todo - 16'(rows);
                    if (w_todo == 16'(rows)) begin              // 权重装完一遍：下一遍从头来
                        w_todo <= w_rows;
                        w_ptr  <= w_addr;
                        passes <= passes - 16'd1;
                    end
                end else begin
                    x_slot <= x_wrap ? '0 : x_slot + 8'd1;
                    x_base <= x_wrap ? '0 : x_base + words[AW-1:0];
                    x_todo <= x_todo - 16'(rows);
                end
            end
            // ── 手里有几组：装好一组加一，用完一组减一；常驻的权重用完了也还在 ──
            x_count <= x_count + 8'(finish && !is_w) - 8'(x_free);
            w_count <= w_count + 8'(finish && is_w)  - 8'(w_free && !resident);
            if (w_free) w_used <= (w_used == w_tiles - 16'd1) ? '0 : w_used + 16'd1;
        end
    end

    logic unused;
    assign unused = &{1'b0, rsp.w_ready};
endmodule
