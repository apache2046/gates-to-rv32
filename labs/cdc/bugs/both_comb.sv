// 和 both_cross.sv 只差一处：与门的输出直接进了同步器，中间没有存一级
module both_cross (
    input  logic clk_a,
    input  logic x,
    input  logic y,
    input  logic clk_b,
    output logic both_b
);
    logic x_a, y_a, both;

    always_ff @(posedge clk_a) begin
        x_a <= x;
        y_a <= y;
    end

    and2w u_and (.x(x_a), .y(y_a), .z(both));

    sync2 u_sync (.clk(clk_b), .d(both), .q(both_b));
endmodule
