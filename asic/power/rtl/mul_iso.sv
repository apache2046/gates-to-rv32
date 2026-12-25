// 一个不是每个周期都用得上的 16 × 16 乘法器：输入线上的数每个周期都在变，只有 en 为 1 时才需要结果。
// MODE = 0  操作数直接进乘法器：不要结果的周期，它也在空算
// MODE = 1  en 为 0 时用与门把操作数压成 0（操作数隔离）
// MODE = 2  en 为 0 时用寄存器保住上一次的操作数，乘法器的输入完全不动；结果晚一个周期
module mul_iso #(
    parameter int MODE = 0
) (
    input  logic        clk,
    input  logic        en,
    input  logic [15:0] a, b,
    output logic [31:0] y              // 最近一次 en 为 1 时的乘积
);
    logic [15:0] ma, mb;               // 真正送进乘法器的操作数
    logic [31:0] p;
    logic        take;                 // 这个周期把乘积存下来

    if (MODE == 2) begin : g_hold
        always_ff @(posedge clk) begin
            if (en) begin
                ma <= a;
                mb <= b;
            end
            take <= en;
        end
    end else begin : g_comb
        assign ma   = (MODE == 1) ? a & {16{en}} : a;
        assign mb   = (MODE == 1) ? b & {16{en}} : b;
        assign take = en;
    end

    assign p = ma * mb;
    always_ff @(posedge clk) if (take) y <= p;
endmodule
