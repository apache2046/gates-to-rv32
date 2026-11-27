// 形式验证的“测试台”：没有激励。所有输入都是模块端口，由求解器任意取值。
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
    input logic             pick                // 求解器用它任选一次写入来“盯梢”
);
    logic             in_ready, out_valid;
    logic [WIDTH-1:0] out_data;
    logic [CW-1:0]    count;

    fifo     #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (.*);
    fifo_chk #(.WIDTH(WIDTH), .DEPTH(DEPTH)) chk (.*);        // 和仿真用的是同一份断言

    // 从复位开始：第 0 拍 rst 为 1，之后求解器随意
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // ── 数据正确性：盯住任意一次写入的数据，它必须在排到队首时原样出来 ──
    logic             push, pop;
    logic             tracking = 1'b0;          // 正盯着一个数据
    logic [CW-1:0]    ahead;                    // 它前面还排着几个
    logic [WIDTH-1:0] picked;                   // 它的值

    assign push = in_valid  && in_ready;
    assign pop  = out_valid && out_ready;

    always_ff @(posedge clk) begin
        if (rst) begin
            tracking <= 1'b0;
        end else if (!tracking) begin
            if (push && pick) begin
                tracking <= 1'b1;
                picked   <= in_data;
                ahead    <= count - CW'(pop);
            end
        end else if (pop) begin
            if (ahead == '0) tracking <= 1'b0;
            else             ahead    <= ahead - 1'b1;
        end
    end

    always @(posedge clk) begin
        if (!rst && tracking && ahead == '0) begin
            a_data: assert (out_valid && out_data == picked);
        end
    end

`ifdef INVARIANTS
    // ── 归纳证明用的不变量：把检查器的记录和 FIFO 内部的状态“对上账” ──
    logic [CW-1:0] slot;                        // 被盯的数据现在存在哪个单元
    assign slot = CW'(dut.rd_addr) + ahead;
    always @(posedge clk) begin
        if (!rst) begin
            i_count: assert (count == dut.wr_ptr - dut.rd_ptr);             // 模型的计数 = 两个指针之差
            i_bound: assert (count <= CW'(DEPTH));                         // 而且不会超过深度
            if (tracking) begin
                i_ahead: assert (ahead < count);                           // 被盯的数据确实还在队列里
                i_slot:  assert (dut.mem[slot[CW-2:0]] == picked);         // 而且存储器里存的就是它
            end
        end
    end
`endif

    // ── 覆盖目标：让求解器找一条能走到这里的输入序列 ──
    always @(posedge clk) begin
        if (!rst) begin
            c_full:  cover (count == CW'(DEPTH));
            c_drain: cover (started && count == '0 && !tracking && $past(tracking));    // 盯的数据走完了全程
        end
    end
endmodule
