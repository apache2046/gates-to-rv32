// 练习 6.1：把序列检测器改成 Mealy 型。
// hit 在“第三位到来的那一拍”就为 1（组合输出，取决于当前状态和 din），比 Moore 型早一拍。
// 这样只需要三个状态。状态转移已经写好，补上 hit。
module seq101m (
    input  logic clk,
    input  logic rst,
    input  logic din,
    output logic hit
);
    typedef enum logic [1:0] {IDLE, S1, S10} state_t;
    state_t state, next;

    always_ff @(posedge clk) begin
        if (rst) state <= IDLE;
        else     state <= next;
    end

    always_comb begin
        next = state;
        case (state)
            IDLE:    if (din) next = S1; else next = IDLE;
            S1:      if (din) next = S1; else next = S10;
            S10:     if (din) next = S1; else next = IDLE;    // 命中之后，最后那个 1 可以当作下一个 101 的开头
            default: next = IDLE;
        endcase
    end

    assign hit = 1'b0;      // TODO：什么状态下、din 是什么值时算命中？
endmodule
