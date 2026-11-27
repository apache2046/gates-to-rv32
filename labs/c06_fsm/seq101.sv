// 序列检测器：串行输入 din 每拍来一位，最近三位是 1、0、1 时 hit 为 1。
// 允许重叠：10101 里有两个 101。
module seq101 (
    input  logic clk,
    input  logic rst,
    input  logic din,
    output logic hit
);
    // 状态的含义是“到目前为止，已经凑出了目标序列的哪一段”
    typedef enum logic [1:0] {
        IDLE,       // 什么都还没凑出来
        S1,         // 最近一位是 1
        S10,        // 最近两位是 1 0
        S101        // 最近三位是 1 0 1：命中
    } state_t;

    state_t state, next;

    // ① 状态寄存器：时钟沿把“下一个状态”变成“当前状态”
    always_ff @(posedge clk) begin
        if (rst) state <= IDLE;
        else     state <= next;
    end

    // ② 下一状态逻辑：根据当前状态和输入，决定往哪里走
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

    // ③ 输出逻辑：只看当前状态（Moore 型）
    assign hit = (state == S101);
endmodule
