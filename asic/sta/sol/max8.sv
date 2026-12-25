// 练习 max8 的参考答案：中间那级寄存器往前挪，放在第一层比较之后
module max8 (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_valid,
    input  logic [127:0] x,
    input  logic [15:0]  mask,
    output logic         out_valid,
    output logic [15:0]  y
);
    function automatic logic [15:0] bigger(input logic [15:0] p, input logic [15:0] q);
        bigger = (p > q) ? p : q;
    endfunction

    // 第一段：收下输入
    logic [127:0] x_q;
    logic [15:0]  mask_q;
    logic         v_q;
    always_ff @(posedge clk) begin
        x_q    <= x;
        mask_q <= mask;
        v_q    <= in_valid && !rst;
    end

    // 第二段：第一、二层。切在这里只要存 2 个数；切在第一层之后要存 4 个
    logic [15:0] l1 [4];
    logic [15:0] l2_q [2];
    logic [15:0] mask_q2;
    logic        v_q2;
    for (genvar i = 0; i < 4; i++) assign l1[i] = bigger(x_q[32*i +: 16], x_q[32*i+16 +: 16]);
    always_ff @(posedge clk) begin
        l2_q[0] <= bigger(l1[0], l1[1]);
        l2_q[1] <= bigger(l1[2], l1[3]);
        mask_q2 <= mask_q;                       // 陪着数据走，一级也不能少
        v_q2    <= v_q && !rst;
    end

    // 第三段：最后一层，再异或
    always_ff @(posedge clk) begin
        y         <= bigger(l2_q[0], l2_q[1]) ^ mask_q2;
        out_valid <= v_q2 && !rst;
    end
endmodule
