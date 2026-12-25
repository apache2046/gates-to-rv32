// 错误版本：第一个周期一到就把结果收了，约束里写的却是两个周期
module mul2 (
    input  logic        clk,
    input  logic        rst,
    input  logic        in_valid,
    output logic        in_ready,
    input  logic [15:0] a, b,
    output logic        out_valid,
    output logic [31:0] p
);
    logic [15:0] a_q, b_q;
    logic        take, first, second, p_en;

    assign in_ready = !first;                    // 第一个周期不收新的，操作数就不会变
    assign take     = in_valid && in_ready;
    assign p_en     = first;                     // 错：操作数才稳了一个周期

    always_ff @(posedge clk) begin
        if (rst) begin
            {first, second, out_valid} <= 3'b000;
        end else begin
            first     <= take;
            second    <= first;
            out_valid <= p_en;
        end
    end

    always_ff @(posedge clk) if (take) {a_q, b_q} <= {a, b};
    always_ff @(posedge clk) if (p_en) p <= a_q * b_q;

`ifndef SYNTHESIS
    // “两个周期”是写进约束里的一句承诺，用断言守着：收结果的时候，操作数必须已经稳了一个周期以上
    logic [31:0] ab_last;
    always_ff @(posedge clk) begin
        ab_last <= {a_q, b_q};
        if (!rst && p_en) a_stable: assert ({a_q, b_q} == ab_last);
    end
`endif
endmodule
