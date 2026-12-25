// 配合 gcd_4phase.sv 的派活方：start 一直举到看见 done；取走结果、放下 start 之后，还要等 done 也放下。
module caller (
    input  logic        clk,
    input  logic        rst,
    input  logic [7:0]  nap,
    output logic        start,
    output logic [15:0] a,
    output logic [15:0] b,
    input  logic        done,
    input  logic [15:0] g,
    output logic        finished,
    output logic [15:0] sum
);
    typedef enum logic [2:0] {GIVE, AWAY, LOOK, DROP, OVER} state_t;
    state_t     state;
    logic [1:0] idx;
    logic [7:0] rest;

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= GIVE;
            idx   <= 2'd0;
            sum   <= '0;
            rest  <= '0;
            start <= 1'b0;
        end else begin
            case (state)
                GIVE: begin
                    start <= 1'b1;
                    case (idx)
                        2'd0:    begin a <= 16'd48;  b <= 16'd18; end
                        2'd1:    begin a <= 16'd100; b <= 16'd75; end
                        default: begin a <= 16'd17;  b <= 16'd5;  end
                    endcase
                    rest <= nap;
                    if (nap == '0) state <= LOOK;
                    else           state <= AWAY;
                end
                AWAY: begin
                    rest <= rest - 1'b1;
                    if (rest == 8'd1) state <= LOOK;
                end
                LOOK: if (done) begin
                    sum   <= sum + g;
                    start <= 1'b0;
                    state <= DROP;
                end
                DROP: if (!done) begin
                    idx <= idx + 1'b1;
                    if (idx == 2'd2) state <= OVER;
                    else             state <= GIVE;
                end
                default: ;
            endcase
        end
    end

    assign finished = (state == OVER);
endmodule
