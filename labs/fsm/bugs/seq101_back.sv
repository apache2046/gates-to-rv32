// 序列检测器：din 每个周期来一位，最近三位是 1、0、1 时 hit 为 1。
// 错误版本之一。和 seq101.sv 只差一个箭头。
module seq101 (
    input  logic clk,
    input  logic rst,
    input  logic din,
    output logic hit
);
    typedef enum logic [1:0] {IDLE, S1, S10, S101} state_t;
    state_t state, next;

    always_ff @(posedge clk) begin
        if (rst) state <= IDLE;
        else     state <= next;
    end

    always_comb begin
        next = state;
        case (state)
            IDLE:    if (din) next = S1;   else next = IDLE;
            S1:      if (din) next = S1;   else next = S10;
            S10:     if (din) next = S101; else next = IDLE;
            S101:    if (din) next = S1;   else next = IDLE;
            default: next = IDLE;
        endcase
    end

    assign hit = (state == S101);
endmodule
