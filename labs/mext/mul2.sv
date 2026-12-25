// 同样的乘法切成两步：第一个周期算四个 16 × 16 位的部分积，第二个周期把它们加起来。
// 结果晚一个周期，但仍然每个周期都能进一条。core_sys 的 X 段和 M 段各做一步，写法和这里一样。
module mul2 (
    input  logic        clk,
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [1:0]  op,
    output logic [31:0] y
);
    logic [31:0] a_q, b_q;
    logic [1:0]  op_q;
    always_ff @(posedge clk) begin
        a_q  <= a;
        b_q  <= b;
        op_q <= op;
    end

    // ── 第一步 ──  a = ah × 2^16 + al：低半是无符号的 16 位，高半带着符号，17 位
    logic signed [16:0] ah, al, bh, bl;
    assign ah = {a_q[31] && op_q != 2'b11, a_q[31:16]};
    assign bh = {b_q[31] && !op_q[1], b_q[31:16]};
    assign al = {1'b0, a_q[15:0]};
    assign bl = {1'b0, b_q[15:0]};

    logic [31:0]        ll, hh;
    logic signed [33:0] lh, hl;
    logic               high;
    always_ff @(posedge clk) begin
        ll   <= al * bl;
        lh   <= al * bh;
        hl   <= ah * bl;
        hh   <= ah * bh;
        high <= (op_q != 2'b00);        // mul 要低 32 位，其余要高 32 位
    end

    // ── 第二步 ──
    logic signed [34:0] mid;
    logic [47:0]        top;            // 乘积的第 63:16 位
    assign mid = lh + hl;
    assign top = {hh, ll[31:16]} + {{13{mid[34]}}, mid};
    always_ff @(posedge clk) y <= high ? top[47:16] : {top[15:0], ll[15:0]};
endmodule
