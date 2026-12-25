// 派活的一方：依次把三对数交给 gcd，把三个结果加起来。输出都从触发器里出来。
//   nap：交出去之后先忙别的，过这么多个周期才回头看 done
module caller (
    input  logic        clk,
    input  logic        rst,
    input  logic [7:0]  nap,
    output logic        start,
    output logic [15:0] a,
    output logic [15:0] b,
    input  logic        done,
    input  logic [15:0] g,
    output logic        finished,           // 三个结果都拿到了
    output logic [15:0] sum
);
    typedef enum logic [1:0] {GIVE, AWAY, LOOK, OVER} state_t;
    state_t     state;
    logic [1:0] idx;                        // 第几对数
    logic [7:0] rest;

    always_ff @(posedge clk) begin
        start <= 1'b0;                      // start 只高一个周期
        if (rst) begin
            state <= GIVE;
            idx   <= 2'd0;
            sum   <= '0;
            rest  <= '0;
        end else begin
            case (state)
                GIVE: begin
                    start <= 1'b1;
                    case (idx)
                        2'd0:    begin a <= 16'd48;  b <= 16'd18; end
                        2'd1:    begin a <= 16'd100; b <= 16'd75; end
                        default: begin a <= 16'd17;  b <= 16'd5;  end
                    endcase
                    rest  <= nap;
                    if (nap == '0) state <= LOOK;
                    else           state <= AWAY;
                end
                AWAY: begin                 // 先忙别的
                    rest <= rest - 1'b1;
                    if (rest == 8'd1) state <= LOOK;
                end
                LOOK: if (done) begin       // 看到 done 就取走结果
                    sum <= sum + g;
                    idx <= idx + 1'b1;
                    if (idx == 2'd2) state <= OVER;
                    else             state <= GIVE;
                end
                default: ;                  // OVER：停在这里
            endcase
        end
    end

    assign finished = (state == OVER);
endmodule
