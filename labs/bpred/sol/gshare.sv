// 练习 gshare 的参考答案
module dirpred #(
    parameter int ENTRIES = 1024,               // 2 的幂
    parameter int BITS    = 8                   // 历史记几次
) (
    input  logic        clk,
    input  logic        rst,
    input  logic [31:2] pc,                     // 这条分支的地址
    output logic        guess,                  // 1：猜它跳
    input  logic        learn,                  // 这个周期知道真相了
    input  logic        taken                   // 真相：跳了没有
);
    localparam int IW = $clog2(ENTRIES);
    logic [1:0]    table_q [ENTRIES];
    logic [IW-1:0] slot;
    logic [BITS-1:0] history;                   // 最新的一次在最低位
    logic [1:0]    now, next;

    assign slot  = pc[2 +: IW] ^ (IW'(history) << (IW - BITS));
    assign now   = table_q[slot];
    assign guess = now[1];                      // 2 和 3 猜跳，0 和 1 猜不跳

    always_comb begin                           // 跳了加 1，没跳减 1，到头就停住
        next = now;
        if (taken && now != 2'd3)  next = now + 2'd1;
        if (!taken && now != 2'd0) next = now - 2'd1;
    end

    // 这个沿上 slot 用的还是旧的历史，写的正是刚才查的那一项
    always_ff @(posedge clk) begin
        if (rst)        history <= '0;
        else if (learn) history <= {history[BITS-2:0], taken};
    end
    always_ff @(posedge clk) begin
        if (rst)        for (int i = 0; i < ENTRIES; i++) table_q[i] <= 2'd1;
        else if (learn) table_q[slot] <= next;
    end

    logic unused;                               // 高位的地址没有用来查表：不同的分支可能落在同一项
    assign unused = &{1'b0, pc[31:2+IW]};
endmodule
