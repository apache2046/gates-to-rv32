// 水波，照着 lee.py 一格一格地做：到过的格子排进队列，取出一格，看它的五个邻居，没有到过的记下来、排进去。
// 格子写成一个编号 a = 面·W·H + y·W + x。地图最外面一圈必须是墙，所以 a ± 1、a ± W 都不用查有没有出界。
// 每一格只记两位：第几圈除以 3 的余数，加 1；0 是还没有到。
module lee_queue #(
    parameter int  W  = 16,                    // 一行几格
    parameter int  H  = 12,                    // 几行
    parameter int  Q  = 256,                   // 队列放得下几格，2 的幂
    localparam int A  = W * H,                 // 一面有几格
    localparam int AW = $clog2(2 * A),
    localparam int QW = $clog2(Q)
) (
    input  logic          clk,
    input  logic          rst,
    input  logic          map_we,              // 装地图：一次一格，1 是墙
    input  logic [AW-1:0] map_a,
    input  logic          map_wall,
    input  logic          start,
    input  logic [AW-1:0] src,
    input  logic [AW-1:0] dst,
    output logic          busy,
    output logic          done,                // 一个周期的脉冲，found 说找到了没有
    output logic          found,
    output logic          step,                // 找到以后从终点往回报路：step 是 1 的周期，at 是路上的一格
    output logic [AW-1:0] at,
    output logic          full                 // 队列放不下了：Q 太小，这一次的结果不能信
);
    typedef enum logic [2:0] {IDLE, CLEAR, TAKE, LOOK, BACK} state_t;
    state_t state;

    logic          wall  [2 * A];
    logic [1:0]    mark  [2 * A];
    logic [AW+1:0] queue [Q];                  // 排队的格子：{记号, 编号}

    logic [QW:0]   head, tail;                 // 比地址多一位，分得清空和满
    logic [AW-1:0] here, look_a, q_a;
    logic [1:0]    cur, nxt, old, q_mark;
    logic          q_wall, fresh;
    logic [2:0]    k;                          // 正在看第几个邻居

    assign nxt = (cur == 2'd3) ? 2'd1 : cur + 2'd1;
    assign old = (cur == 2'd1) ? 2'd3 : cur - 2'd1;

    always_comb begin
        case (k)                               // 上、下、左、右、正下方的另一面
            3'd0:    look_a = here - AW'(W);
            3'd1:    look_a = here + AW'(W);
            3'd2:    look_a = here - AW'(1);
            3'd3:    look_a = here + AW'(1);
            default: look_a = (here < AW'(A)) ? here + AW'(A) : here - AW'(A);
        endcase
    end

    // 读口：这个周期给出邻居的编号，下个周期知道它是不是墙、到过没有
    always_ff @(posedge clk) begin
        q_wall <= wall[look_a];
        q_mark <= mark[look_a];
        q_a    <= look_a;
    end
    assign fresh = (state == LOOK) && (k != 3'd0) && !q_wall && (q_mark == 2'd0);

    always_ff @(posedge clk) begin
        if (map_we)              wall[map_a] <= map_wall;
        if (state == CLEAR)      mark[here]  <= (here == src) ? 2'd1 : 2'd0;
        else if (fresh)          mark[q_a]   <= nxt;                      // 排队之前就记下来，它不会排两次
        if (fresh)               queue[tail[QW-1:0]] <= {nxt, q_a};
        else if (state == CLEAR) queue[0]    <= {2'd1, src};              // 队列里先只有起点
    end

    assign busy = (state != IDLE);

    always_ff @(posedge clk) begin
        done <= 1'b0;
        step <= 1'b0;
        if (rst) begin
            state <= IDLE;
            found <= 1'b0;
            full  <= 1'b0;
        end else begin
            case (state)
                IDLE: if (start) begin
                    state <= CLEAR;
                    here  <= '0;
                    found <= (src == dst);
                    full  <= 1'b0;
                    head  <= '0;
                    tail  <= (QW + 1)'(1);
                    cur   <= 2'd1;
                end

                CLEAR: begin                   // 清记号也得一格一格来
                    here <= here + AW'(1);
                    if (here == AW'(2 * A - 1)) begin
                        state <= TAKE;
                        if (found) state <= BACK;                         // 起点就是终点
                        here  <= dst;
                        at    <= dst;
                        step  <= found;
                        k     <= '0;
                    end
                end

                TAKE: begin
                    k <= '0;
                    if (head == tail) begin    // 没有格子可看了：到不了
                        state <= IDLE;
                        done  <= 1'b1;
                    end else begin
                        {cur, here} <= queue[head[QW-1:0]];
                        head        <= head + (QW + 1)'(1);
                        state       <= LOOK;
                    end
                end

                LOOK: begin
                    k <= k + 3'd1;
                    if (k == 3'd5) state <= TAKE;
                    if (fresh) begin
                        tail <= tail + (QW + 1)'(1);
                        if (tail - head == (QW + 1)'(Q)) full <= 1'b1;
                        if (q_a == dst) begin
                            found <= 1'b1;
                            state <= BACK;
                            here  <= dst;
                            at    <= dst;
                            step  <= 1'b1;
                            cur   <= nxt;
                            k     <= '0;
                        end
                    end
                end

                BACK: begin                    // 去记号是上一圈的那个邻居
                    k <= k + 3'd1;
                    if (here == src) begin
                        state <= IDLE;
                        done  <= 1'b1;
                    end else if (k != 3'd0 && q_mark == old) begin
                        here <= q_a;
                        at   <= q_a;
                        step <= 1'b1;
                        cur  <= old;
                        k    <= '0;
                    end
                end

                default: state <= IDLE;
            endcase
        end
    end
endmodule
