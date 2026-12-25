// 练习：给售货机加一个退币键。
//
// 原来的规矩都不变（一瓶 15 角，coin5 / coin10 / vend / change 的含义和 vending.sv 一样），新增：
//   cancel    顾客按退币键，高一个周期
//   refund5   高一个周期：退回一枚 5 角
//   refund10  高一个周期：退回一枚 1 元
//   1. 已经投了 5 角时按 cancel，下一个周期 refund5 为 1；已经投了 1 元，下一个周期 refund10 为 1；账清零。
//   2. 没有投过钱，或者正在出货、正在退币的那个周期，按 cancel 没有作用。
//   3. 同一个周期既投币又按 cancel：硬币照收，cancel 这一次不算。
//   4. 正在退币的那个周期投进来的硬币，算下一瓶的（和出货的那个周期一样）。
//
// 下面是 vending.sv 的原样，refund5 和 refund10 永远是 0。先在纸上把状态图改好，再来改代码。
module refund (
    input  logic clk,
    input  logic rst,
    input  logic coin5,
    input  logic coin10,
    input  logic cancel,
    output logic vend,
    output logic change,
    output logic refund5,
    output logic refund10
);
    typedef enum logic [2:0] {S0, S5, S10, S15, S20} state_t;
    state_t state, next;

    always_ff @(posedge clk) begin
        if (rst) state <= S0;
        else     state <= next;
    end

    always_comb begin
        next = state;
        case (state)
            S0:       if (coin5) next = S5;  else if (coin10) next = S10;
            S5:       if (coin5) next = S10; else if (coin10) next = S15;
            S10:      if (coin5) next = S15; else if (coin10) next = S20;
            S15, S20: if (coin5) next = S5;  else if (coin10) next = S10; else next = S0;
            default:  next = S0;
        endcase
    end

    assign vend     = (state == S15) || (state == S20);
    assign change   = (state == S20);
    assign refund5  = 1'b0;
    assign refund10 = 1'b0;

    logic unused;
    assign unused = cancel;         // 用上 cancel 之后，把这两行删掉
endmodule
