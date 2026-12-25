// 练习：1 0 1 1 检测器，重叠和不重叠两种规矩。
//   din 每个周期来一位。凑齐 1 0 1 1 之后的那个周期，hit 为 1（和 seq101 一样，是 Moore 型）。
//   OVERLAP = 1：凑齐之后，结尾的那个 1 可以当下一个 1 0 1 1 的开头。1 0 1 1 0 1 1 命中两次。
//   OVERLAP = 0：凑齐之后从头开始，用过的位不再用。1 0 1 1 0 1 1 只命中一次。
//
// 先在纸上画两张状态图，数一数它们差在哪几个箭头上。需要几个状态，自己定。
module det1011 #(
    parameter bit OVERLAP = 1'b1
) (
    input  logic clk,
    input  logic rst,
    input  logic din,
    output logic hit
);
    typedef enum logic [2:0] {IDLE} state_t;        // 补上其余的状态
    state_t state, next;

    always_ff @(posedge clk) begin
        if (rst) state <= IDLE;
        else     state <= next;
    end

    always_comb begin
        next = state;
        // 补上转移
    end

    assign hit = 1'b0;                              // 补上输出

    logic unused;
    assign unused = &{1'b0, din, OVERLAP};          // 用上之后把这两行删掉
endmodule
