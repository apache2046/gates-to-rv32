// 找：requires an explicit cast
// 意思：把整数、或者 `条件 ? A : B` 的结果赋给枚举变量
// 办法：写成 `state_t'(…)`，或者改用 `if … else`
module t (input logic clk, rst);
    typedef enum logic {IDLE, RUN} state_t;
    state_t state;
    always_ff @(posedge clk) state <= rst ? IDLE : RUN;
endmodule
