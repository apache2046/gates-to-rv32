// 第二个电路：序列检测器，和状态机那一章的是同一个。in[1] 每个周期送来一位，刚凑成 101 时 out[0] 为 1。
module seq101 (
    input  logic       clk,
    input  logic [7:0] in,                      // in[0] 复位，in[1] 数据
    output logic [7:0] out                      // out[0] 凑成了，out[2:1] 状态
);
    typedef enum logic [1:0] {IDLE, S1, S10, S101} state_t;
    state_t state;
    always_ff @(posedge clk)
        if (in[0]) state <= IDLE;
        else
            case (state)
                IDLE:    if (in[1]) state <= S1;
                S1:      if (!in[1]) state <= S10;
                S10:     if (in[1]) state <= S101;
                         else state <= IDLE;
                default: if (in[1]) state <= S1;
                         else state <= S10;
            endcase
    assign out = {5'd0, state, state == S101};

    logic unused;
    assign unused = &{1'b0, in[7:2]};
endmodule
