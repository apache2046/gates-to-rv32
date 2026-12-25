// 练习：路口的红绿灯。
//   1. 绿灯 GREEN_T 个周期 → 黄灯 YELLOW_T 个周期 → 红灯 RED_T 个周期 → 又是绿灯，循环往复。
//      任何时刻恰好亮一盏。复位之后从绿灯开始，绿灯亮满 GREEN_T 个周期。
//   2. 行人按键 walk 高一个周期，什么时候按都可以。按过之后，下一次红灯延长到 WALK_T 个周期，只延长这一次。
//   3. 红灯已经亮起来才按的，留给再下一次红灯。
//
// 不要把“绿灯的第 1、2、3 …… 个周期”画成 8 个状态：状态只要三个，时间交给计数器 cnt。
module traffic #(
    parameter int GREEN_T  = 8,
    parameter int YELLOW_T = 2,
    parameter int RED_T    = 6,
    parameter int WALK_T   = 10
) (
    input  logic clk,
    input  logic rst,
    input  logic walk,
    output logic green,
    output logic yellow,
    output logic red
);
    typedef enum logic [1:0] {GREEN, YELLOW, RED} state_t;

    state_t     state;
    logic [7:0] cnt;                // 这盏灯还要亮几个周期，减到 0 就换下一盏
    logic       walk_req;           // 有人按过，还没有轮到红灯

    always_ff @(posedge clk) begin
        if (rst) begin
            state    <= GREEN;
            cnt      <= 8'(GREEN_T - 1);
            walk_req <= 1'b0;
        end else begin
            if (walk) walk_req <= 1'b1;
            if (cnt != 8'd0) begin
                cnt <= cnt - 8'd1;
            end else begin
                // 补这里：时间到了。按现在的 state 决定换到哪盏灯，cnt 装多少，walk_req 要不要清掉
                state <= GREEN;
            end
        end
    end

    assign green  = (state == GREEN);
    assign yellow = (state == YELLOW);
    assign red    = (state == RED);

    logic unused;
    assign unused = &{1'b0, walk_req, YELLOW_T[0], RED_T[0], WALK_T[0]};     // 用上之后把这两行删掉
endmodule
