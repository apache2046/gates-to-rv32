// 两段式状态机：一段是状态寄存器，一段是“算下一个状态”的组合逻辑
module fsm2 (
    input  logic clk,
    input  logic rst,
    input  logic go,
    input  logic last,
    output logic busy,
    output logic done
);
    typedef enum logic [1:0] {IDLE, RUN, DONE} state_t;   // 波形里看到的是名字，不是 0、1、2
    state_t state, next;

    always_ff @(posedge clk) begin
        if (rst) state <= IDLE;
        else     state <= next;
    end

    always_comb begin
        next = state;                           // 默认：没写到的情况留在原状态
        case (state)
            IDLE:    if (go)   next = RUN;
            RUN:     if (last) next = DONE;
            DONE:    next = IDLE;
            default: next = IDLE;               // 2'b11 不该出现；真出现了，自己回到起点
        endcase
    end

    assign busy = (state == RUN);               // 输出由状态译码得到，是组合逻辑
    assign done = (state == DONE);
endmodule
