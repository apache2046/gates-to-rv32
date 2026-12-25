// clk_a 域里有 x、y 两个条件，clk_b 域想知道“是不是两个都成立”。
// 与门的结果先在 clk_a 域里存一级，再过同步器：从触发器出来的线没有毛刺。
module both_cross (
    input  logic clk_a,
    input  logic x,
    input  logic y,
    input  logic clk_b,
    output logic both_b
);
    logic x_a, y_a, both, both_a;

    always_ff @(posedge clk_a) begin
        x_a <= x;
        y_a <= y;
    end

    and2w u_and (.x(x_a), .y(y_a), .z(both));

    always_ff @(posedge clk_a) both_a <= both;

    sync2 u_sync (.clk(clk_b), .d(both_a), .q(both_b));
endmodule
