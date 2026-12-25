// 练习 gshare：把两位计数器的表改成用“地址 xor 历史”来查。现在的内容就是 twobit.sv，它没有历史。
//   · 历史有 BITS 位，记着最近 BITS 次分支的去向，最新的一次在最低位；复位后是全 0
//   · 历史 xor 在下标的最高 BITS 位上，低位留给地址
//   · 查表和更新用的必须是同一个下标，也就是“猜的那一刻”的历史；更新完计数器，历史才左移一位
// 猜错的次数要和 predict.py 里的 gshare 一次不差。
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
    logic [1:0]    now, next;

    assign slot  = pc[2 +: IW];
    assign now   = table_q[slot];
    assign guess = now[1];                      // 2 和 3 猜跳，0 和 1 猜不跳

    always_comb begin                           // 跳了加 1，没跳减 1，到头就停住
        next = now;
        if (taken && now != 2'd3)  next = now + 2'd1;
        if (!taken && now != 2'd0) next = now - 2'd1;
    end

    always_ff @(posedge clk) begin
        if (rst)        for (int i = 0; i < ENTRIES; i++) table_q[i] <= 2'd1;
        else if (learn) table_q[slot] <= next;
    end

    logic unused;                               // 高位的地址没有用来查表：不同的分支可能落在同一项
    assign unused = &{1'b0, pc[31:2+IW]};
endmodule
