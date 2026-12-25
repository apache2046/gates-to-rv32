// 参考答案：1 0 1 1 检测器。两种规矩只差一个箭头：凑齐之后又来一个 0，去哪里
module det1011 #(
    parameter bit OVERLAP = 1'b1
) (
    input  logic clk,
    input  logic rst,
    input  logic din,
    output logic hit
);
    typedef enum logic [2:0] {IDLE, S1, S10, S101, S1011} state_t;
    state_t state, next;

    always_ff @(posedge clk) begin
        if (rst) state <= IDLE;
        else     state <= next;
    end

    always_comb begin
        next = state;
        case (state)
            IDLE:    if (din) next = S1;    else next = IDLE;
            S1:      if (din) next = S1;    else next = S10;
            S10:     if (din) next = S101;  else next = IDLE;
            S101:    if (din) next = S1011; else next = S10;    // 1 0 1 0：结尾的 1 0 还能用
            S1011: begin
                if (din)          next = S1;                    // 两种规矩都一样：最近一位是 1
                else if (OVERLAP) next = S10;                   // 结尾的 1 加上这个 0，已经是 1 0
                else              next = IDLE;                  // 结尾的 1 用掉了，只剩这个 0
            end
            default: next = IDLE;
        endcase
    end

    assign hit = (state == S1011);
endmodule
