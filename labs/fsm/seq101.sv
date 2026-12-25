// 序列检测器：din 每个周期来一位，最近三位是 1、0、1 时 hit 为 1。
// 允许重叠：1 0 1 0 1 里有两个 1 0 1。
module seq101 (
    input  logic clk,
    input  logic rst,
    input  logic din,
    output logic hit
);
    // 状态的含义：到目前为止，已经凑出了目标序列的哪一段
    typedef enum logic [1:0] {
        IDLE,       // 什么都还没凑出来
        S1,         // 最近一位是 1
        S10,        // 最近两位是 1 0
        S101        // 最近三位是 1 0 1：凑齐了
    } state_t;

    state_t state, next;

    // ① 状态寄存器：时钟沿一到，“下一个状态”变成“当前状态”
    always_ff @(posedge clk) begin
        if (rst) state <= IDLE;
        else     state <= next;
    end

    // ② 下一状态逻辑：站在当前状态上，看这一位是什么，决定往哪里走
    always_comb begin
        next = state;
        case (state)
            IDLE:    if (din) next = S1;   else next = IDLE;
            S1:      if (din) next = S1;   else next = S10;
            S10:     if (din) next = S101; else next = IDLE;
            S101:    if (din) next = S1;   else next = S10;
            default: next = IDLE;
        endcase
    end

    // ③ 输出逻辑：只看当前状态
    assign hit = (state == S101);
endmodule
