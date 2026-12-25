// 序列检测器：din 每个周期来一位，最近三位是 1、0、1 时 hit 为 1。允许重叠。和 labs/fsm 里的行为相同。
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
            IDLE:    next = din ? S1 : IDLE;
            S1:      next = din ? S1 : S10;
            S10:     next = din ? S101 : IDLE;
            S101:    next = din ? S1 : IDLE;
            default: next = IDLE;
        endcase
    end

    assign hit = (state == S101);
endmodule
