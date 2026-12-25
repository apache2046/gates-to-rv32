// arb 的参考答案：两次“找最低位的 1”，一次只看上次之后的，一次看全部
module arb #(
    parameter int N  = 4,
    parameter bit RR = 1'b1
) (
    input  logic         clk,
    input  logic         rst,
    input  logic [N-1:0] req,
    input  logic         ready,
    output logic [N-1:0] grant
);
    logic [N-1:0] mask;                  // 为 1 的位：排在“上次那一家”后面，这一轮优先看
    logic [N-1:0] held;                  // 发出去还没被用掉的授权；全 0 表示没有
    logic [N-1:0] hi, pick;

    // x & −x 只留下最低位的那个 1：固定优先级就是这一个式子
    assign hi    = req & mask;
    assign pick  = (|hi) ? (hi & (~hi + 1'b1)) : (req & (~req + 1'b1));
    assign grant = (|held) ? held : pick;

    always_ff @(posedge clk) begin
        if (rst)        held <= '0;
        else if (ready) held <= '0;
        else            held <= grant;
    end

    // 用掉授权的是第 i 位，下一轮先看第 i + 1 位往上。grant − 1 是第 i 位以下全 1，
    // 或上 grant 再取反，正好是第 i 位以上全 1；固定优先级时 mask 一直是 0
    always_ff @(posedge clk) begin
        if (rst)                         mask <= '0;
        else if (RR && ready && |grant)  mask <= ~(grant | (grant - 1'b1));
    end
endmodule
