// 工具：Icarus
// 现象：不认
// 说明：枚举变量 `= 条件 ? A : B`
// 改法：用 `if … else`，或者套上 `state_t'(…)`
module t;
    typedef enum logic {IDLE, RUN} state_t;
    logic go = 1'b1;
    state_t s;
    always_comb s = go ? RUN : IDLE;
    initial #1 if (s == RUN) $display("PASS");
endmodule
