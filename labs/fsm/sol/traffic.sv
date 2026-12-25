// 参考答案：路口的红绿灯。三个状态，一个倒着数的计数器，一只记住“有人按过”的触发器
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
                case (state)
                    GREEN: begin
                        state <= YELLOW;
                        cnt   <= 8'(YELLOW_T - 1);
                    end
                    YELLOW: begin
                        state <= RED;
                        // 恰好在换灯的这个周期按下的也算，所以 walk 和 walk_req 都要看
                        cnt      <= (walk || walk_req) ? 8'(WALK_T - 1) : 8'(RED_T - 1);
                        walk_req <= 1'b0;
                    end
                    default: begin              // RED，以及不该出现的编码
                        state <= GREEN;
                        cnt   <= 8'(GREEN_T - 1);
                    end
                endcase
            end
        end
    end

    assign green  = (state == GREEN);
    assign yellow = (state == YELLOW);
    assign red    = (state == RED);
endmodule
