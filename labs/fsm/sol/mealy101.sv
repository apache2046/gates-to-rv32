// 参考答案：Mealy 型的 1 0 1 检测器
module mealy101 (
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
            S10:     if (din) next = S1; else next = IDLE;
            default: next = IDLE;
        endcase
    end

    assign hit = (state == S10) && din;     // 已经有了 1 0，此刻来的又是 1
endmodule
