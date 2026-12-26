// 练习 band 的参考答案：每一圈只扫前沿上面一行到前沿下面一行。和 lee_row.sv 不同的地方写着“前沿”。
// 水波，一个时钟看一整行：正反两面并排放在一个 2W 位的字里，这些格子同时往外走一步。
// 每一格只记两位：第几圈除以 3 的余数，加 1；0 是还没有到。相邻两圈的记号永远不同，往回走够用了。
// 地图最外面一圈必须是墙（pcb/flow/lib/walls.py 也是这样画的），所以这里不查有没有出界。
module lee_row #(
    parameter int  W  = 16,                    // 一行几格
    parameter int  H  = 12,                    // 几行
    localparam int N  = 2 * W,
    localparam int XW = $clog2(N),
    localparam int YW = $clog2(H)
) (
    input  logic          clk,
    input  logic          rst,
    // 装地图：一次一行，1 是墙。低 W 位是正面，高 W 位是反面
    input  logic          map_we,
    input  logic [YW-1:0] map_y,
    input  logic [N-1:0]  map_wall,
    // 找一条路：y 是第几行，x 是字里的第几位（反面要加 W）
    input  logic          start,
    input  logic [YW-1:0] src_y,
    input  logic [XW-1:0] src_x,
    input  logic [YW-1:0] dst_y,
    input  logic [XW-1:0] dst_x,
    output logic          busy,
    output logic          done,                // 一个周期的脉冲，found 说找到了没有
    output logic          found,
    // 找到以后从终点往回报路：step 是 1 的周期，(at_y, at_x) 是路上的一格，两头都报
    output logic          step,
    output logic [YW-1:0] at_y,
    output logic [XW-1:0] at_x
);
    typedef enum logic [2:0] {IDLE, CLEAR, READY, SWEEP, BACK} state_t;
    state_t state;

    // 扫的时候写第 y 行、读第 y + 2 行，撞不上，不用综合器补上“撞上了就读旧值”的电路
    (* no_rw_check *) logic [N-1:0] wall [H];
    (* no_rw_check *) logic [N-1:0] hi   [H];  // 每一格的两位记号分开放
    (* no_rw_check *) logic [N-1:0] lo   [H];

    logic [1:0] cur, nxt, old;                 // 这一圈、下一圈、上一圈的记号：1 → 2 → 3 → 1
    assign nxt = (cur == 2'd3) ? 2'd1 : cur + 2'd1;
    assign old = (cur == 2'd1) ? 2'd3 : cur - 2'd1;

    // 读口：地址给出去，下一个周期三个字一起回来
    logic [YW-1:0] ra, y;
    logic [N-1:0]  q_wall, q_hi, q_lo;
    always_ff @(posedge clk) begin
        q_wall <= wall[ra];
        q_hi   <= hi[ra];
        q_lo   <= lo[ra];
    end

    // 三行的窗口：above 是上一行，m_ 是中间的第 y 行，刚读出来的 q_ 是下一行
    logic [N-1:0] above, below, here, grow, fresh, m_wall, m_hi, m_lo;
    assign below = (q_hi ~^ {N{cur[1]}}) & (q_lo ~^ {N{cur[0]}});        // 哪些格子属于这一圈
    assign here  = (m_hi ~^ {N{cur[1]}}) & (m_lo ~^ {N{cur[0]}});
    assign grow  = above | below | (here << 1) | (here >> 1) | {here[W-1:0], here[N-1:W]};
    assign fresh = grow & ~m_wall & ~(m_hi | m_lo);                      // 不是墙，也还没有到过

    // 前沿：这一圈的格子最上面在第 top 行，最下面在第 bot 行；n_ 是正在数的下一圈
    logic [YW-1:0] top, bot, n_top, n_bot;
    logic          any, blank;                 // any：下一圈已经有格子了；blank：窗口中间还没有真的内容
    logic          news, last;
    assign news = (fresh != '0) && !blank;
    assign last = (y == bot + YW'(1)) || (y == YW'(H - 2));

    // 写口：清零的时候只留下起点；扫的时候把新到的格子记成下一圈
    logic         we;
    logic [N-1:0] d_hi, d_lo;
    always_comb begin
        we   = (state == CLEAR) || (state == SWEEP && !blank);       // 前沿：没有读过的行不能写
        d_hi = m_hi | (fresh & {N{nxt[1]}});
        d_lo = m_lo | (fresh & {N{nxt[0]}});
        if (state == CLEAR) begin
            d_hi = '0;
            d_lo = '0;
            if (y == src_y) d_lo[src_x] = 1'b1;
        end
    end
    always_ff @(posedge clk) begin
        if (we) begin
            hi[y] <= d_hi;
            lo[y] <= d_lo;
        end
        if (map_we) wall[map_y] <= map_wall;
    end

    // 往回走：依次读上、中、下三行，看哪个邻居的记号是上一圈
    logic [1:0]    k;
    logic [XW-1:0] flip;                       // 正下方的另一面是第几位
    logic          up, left, right, down, hit;
    assign flip = (at_x < XW'(W)) ? at_x + XW'(W) : at_x - XW'(W);
    assign down = ({q_hi[at_x], q_lo[at_x]} == old);
    assign hit  = (y == dst_y) && fresh[dst_x] && !blank;

    always_comb begin
        case (state)
            SWEEP:   ra = y + YW'(2);          // 下一个周期，窗口的下面一行
            BACK:    ra = (k == 2'd0) ? at_y - YW'(1) : (k == 2'd1) ? at_y : at_y + YW'(1);
            default: ra = top - YW'(1);        // 前沿的上面一行
        endcase
    end

    assign busy = (state != IDLE);

    always_ff @(posedge clk) begin
        done <= 1'b0;
        step <= 1'b0;
        if (rst) begin
            state <= IDLE;
            found <= 1'b0;
        end else begin
            case (state)
                IDLE: if (start) begin
                    state <= CLEAR;
                    y     <= '0;
                    top   <= src_y;            // 前沿：起点那一圈只有一行
                    bot   <= src_y;
                    cur   <= 2'd1;             // 起点是第 0 圈，记号 1
                    found <= (src_y == dst_y) && (src_x == dst_x);
                end

                CLEAR: begin
                    y <= y + YW'(1);
                    if (y == YW'(H - 1)) state <= READY;
                end

                READY: begin                   // 窗口摆到前沿的上面；下一个周期读到 top - 1 行
                    y      <= top - YW'(2);
                    blank  <= 1'b1;
                    any    <= 1'b0;
                    above  <= '0;
                    m_wall <= '1;
                    m_hi   <= '0;
                    m_lo   <= '0;
                    k      <= '0;
                    at_y   <= dst_y;
                    at_x   <= dst_x;
                    step   <= found;
                    state  <= SWEEP;
                    if (found) state <= BACK;
                end

                SWEEP: begin                   // 窗口每个周期往下滑一行
                    y      <= y + YW'(1);
                    blank  <= 1'b0;
                    above  <= here;
                    m_wall <= q_wall;
                    m_hi   <= q_hi;
                    m_lo   <= q_lo;
                    any    <= any || news;
                    if (news && !any) n_top <= y;
                    if (news)         n_bot <= y;
                    if (hit) found <= 1'b1;
                    if (hit || (last && !blank)) begin
                        top   <= any ? n_top : y;
                        bot   <= news ? y : n_bot;
                        cur   <= nxt;
                        state <= READY;
                        if (!hit && !any && !news) begin       // 一格也没有多出来：到不了
                            state <= IDLE;
                            done  <= 1'b1;
                        end
                    end
                end

                BACK: begin
                    k <= k + 2'd1;
                    if (k == 2'd0 && at_y == src_y && at_x == src_x) begin
                        state <= IDLE;
                        done  <= 1'b1;
                    end
                    if (k == 2'd1) up <= ({q_hi[at_x], q_lo[at_x]} == old);
                    if (k == 2'd2) begin
                        left  <= ({q_hi[at_x-1], q_lo[at_x-1]} == old);
                        right <= ({q_hi[at_x+1], q_lo[at_x+1]} == old);
                    end
                    if (k == 2'd3) begin       // 四个方向都不是，那就是从另一面过来的
                        step <= 1'b1;
                        cur  <= old;
                        if (up)         at_y <= at_y - YW'(1);
                        else if (down)  at_y <= at_y + YW'(1);
                        else if (left)  at_x <= at_x - XW'(1);
                        else if (right) at_x <= at_x + XW'(1);
                        else            at_x <= flip;
                    end
                end

                default: state <= IDLE;
            endcase
        end
    end
endmodule
