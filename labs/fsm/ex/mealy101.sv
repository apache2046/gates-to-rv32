// 练习：Mealy 型的 1 0 1 检测器。
// hit 在“第三位到来的那个周期”就要变成 1，不等时钟沿，所以它既看状态，也看此刻的 din。
// 这样只需要三个状态。转移已经写好了，要改的只有最后一行。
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
            S10:     if (din) next = S1; else next = IDLE;    // 凑齐之后，最后那个 1 可以当下一个 1 0 1 的开头
            default: next = IDLE;
        endcase
    end

    assign hit = 1'b0;      // 改这里：站在哪个状态、din 是几，算凑齐了？
endmodule
