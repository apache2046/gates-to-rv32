// 形式验证的“测试台”：一行激励都没有。所有输入都是这个模块的端口，由求解器任意取值。
module fifo_fv #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 4,
    localparam int CW    = $clog2(DEPTH + 1)
) (
    input logic             clk,
    input logic             rst,
    input logic             in_valid,
    input logic [WIDTH-1:0] in_data,
    input logic             out_ready,
    input logic             pick                // 求解器用它任选一次写入，盯住那个数据
);
    logic             in_ready, out_valid;
    logic [WIDTH-1:0] out_data;
    logic [CW-1:0]    count;

    fifo     #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (.*);
    fifo_chk #(.WIDTH(WIDTH), .DEPTH(DEPTH)) chk (.*);    // 仿真里用的那份检查器，原样拿来

    // 唯一的假设：第一个周期必须复位。之后什么时候再复位，也由求解器决定
    logic first;
    initial first = 1'b1;
    always @(posedge clk) begin
        first <= 1'b0;
        if (first) m_reset: assume (rst);
    end

    // ── 盯住任意一个数据：排在它前面的都走了之后，它必须原样出现在队首 ──
    logic             push, pop;
    logic             tracking;                 // 正盯着一个
    logic [CW-1:0]    ahead;                    // 它前面还排着几个
    logic [WIDTH-1:0] picked;                   // 它写进来时的值

    assign push = in_valid  && in_ready;
    assign pop  = out_valid && out_ready;

    initial tracking = 1'b0;
    always @(posedge clk) begin
        if (rst) begin
            tracking <= 1'b0;
        end else if (!tracking) begin
            if (push && pick) begin             // 就盯这一个
                tracking <= 1'b1;
                picked   <= in_data;
                ahead    <= count - CW'(pop);
            end
        end else if (pop) begin                 // 队首走了一个
            if (ahead == '0) tracking <= 1'b0;
            else             ahead    <= ahead - 1'b1;
        end
    end

    always @(posedge clk)
        if (!rst && tracking && ahead == '0)
            a_data: assert (out_valid && out_data == picked);

`ifdef INVARIANT
    // ── 归纳证明用的不变式：检查器的账，要和 FIFO 内部的状态对得上 ──
    logic [CW-1:0] slot;                        // 盯着的那个存在第几格
    assign slot = CW'(dut.rd_addr) + ahead;
    always @(posedge clk) begin
        if (!rst && !first) begin
            i_count: assert (count == CW'(dut.wr_ptr - dut.rd_ptr));    // 个数 = 两个指针之差
            i_bound: assert (count <= CW'(DEPTH));                      // 不会超过深度
            if (tracking) begin
                i_ahead: assert (ahead < count);                        // 它确实还在队列里
                i_slot:  assert (dut.mem[slot[CW-2:0]] == picked);      // 那一格里存的就是它
            end
        end
    end
`endif

`ifdef EASY
    // “先简单一点，假设下游总是肯收”
    always @(posedge clk) m_easy: assume (out_ready);
`endif

    // ── 覆盖：这些情形到得了吗 ──
    always @(posedge clk) begin
        if (!rst && !first) begin
            c_full: cover (count == CW'(DEPTH));                    // 队列满过
            c_push: cover (in_valid && count == CW'(DEPTH));        // 满了还有人要写
            c_done: cover (tracking && ahead == '0 && pop);         // 盯着的那个走完了全程
        end
    end
endmodule
