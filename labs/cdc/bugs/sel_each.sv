// 两根选择线都是寄存器的输出，各自规规矩矩过了一个两级同步器，到了对面再合起来用
module sel_cross #(
    parameter int W = 8
) (
    input  logic         clk_a,
    input  logic         rst_a,
    input  logic         swap,
    output logic [1:0]   sel_a,
    input  logic         clk_b,
    input  logic [W-1:0] d0,
    input  logic [W-1:0] d1,
    output logic [1:0]   sel_b,
    output logic [W-1:0] y
);
    logic use0_a, use1_a, use0_b, use1_b;

    always_ff @(posedge clk_a) begin
        if (rst_a) begin
            use0_a <= 1'b1;
            use1_a <= 1'b0;
        end else if (swap) begin
            use0_a <= use1_a;
            use1_a <= use0_a;
        end
    end
    assign sel_a = {use1_a, use0_a};

    sync2 u_sync0 (.clk(clk_b), .d(use0_a), .q(use0_b));
    sync2 u_sync1 (.clk(clk_b), .d(use1_a), .q(use1_b));

    assign sel_b = {use1_b, use0_b};
    assign y     = ({W{sel_b[0]}} & d0) | ({W{sel_b[1]}} & d1);
endmodule
