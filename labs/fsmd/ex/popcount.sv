// 练习：数一数 x 里有几个 1，一个周期看一位；剩下的位全是 0 了就提前结束。
//
// 微操作表已经填好，把它翻译成代码：
//
//   状态  条件        sh              cnt               done   下一状态
//   IDLE  start       sh <= x         cnt <= 0          0      RUN
//   RUN   sh == 0     不变            不变              1      IDLE
//   RUN   其余        sh 右移一位     加上 sh 的最低位  0      RUN
//
// 检查：python3 tools/grade.py fsmd popcount
module popcount #(
    parameter int N = 16
) (
    input  logic                 clk,
    input  logic                 rst,
    input  logic                 start,
    input  logic [N-1:0]         x,
    output logic                 busy,
    output logic                 done,
    output logic [$clog2(N+1)-1:0] cnt
);
    typedef enum logic {IDLE, RUN} state_t;
    state_t       state;
    logic [N-1:0] sh;                       // 还没有看过的位

    always_ff @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state <= IDLE;
            cnt   <= '0;
        end else begin
            case (state)
                IDLE: if (start) begin
                    sh    <= x;
                    // 在这里补上这一行剩下的两格
                end
                RUN: begin
                    // 在这里补上表里的后两行
                end
                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state == RUN);
endmodule
