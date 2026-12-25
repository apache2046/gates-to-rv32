// 自动售货机：一瓶 1.5 元（15 角），只收 5 角和 1 元的硬币。
//   coin5、coin10  投进一枚硬币，对应的信号高一个周期。投币口一次只过一枚，两个信号不会同时为 1
//   vend           高一个周期：掉出一瓶
//   change         高一个周期：找回 5 角
module vending (
    input  logic clk,
    input  logic rst,
    input  logic coin5,
    input  logic coin10,
    output logic vend,
    output logic change
);
    // 状态 = 机器此刻欠顾客多少角
    typedef enum logic [2:0] {
        S0,         // 0 角
        S5,         // 5 角
        S10,        // 10 角
        S15,        // 15 角：刚好，出货
        S20         // 20 角：出货，找 5 角
    } state_t;

    state_t state, next;

    always_ff @(posedge clk) begin
        if (rst) state <= S0;
        else     state <= next;
    end

    always_comb begin
        next = state;                       // 没有投币：留在原地
        case (state)
            S0: begin
                if (coin5)       next = S5;
                else if (coin10) next = S10;
            end
            S5: begin
                if (coin5)       next = S10;
                else if (coin10) next = S15;
            end
            S10: begin
                if (coin5)       next = S15;
                else if (coin10) next = S20;
            end
            S15, S20: begin                 // 正在出货，账已经清了；这时投进来的硬币算下一瓶的
                if (coin5)       next = S5;
                else if (coin10) next = S10;
                else             next = S0;
            end
            default:             next = S0;
        endcase
    end

    assign vend   = (state == S15) || (state == S20);
    assign change = (state == S20);
endmodule
