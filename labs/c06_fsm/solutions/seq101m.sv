// 练习 6.1 参考答案：已经凑出 1 0，并且这一拍来的是 1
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
            S10:     if (din) next = S1; else next = IDLE;
            default: next = IDLE;
        endcase
    end

    assign hit = (state == S10) && din;
endmodule
