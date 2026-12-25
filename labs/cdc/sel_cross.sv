// clk_a 域决定用哪一路数据，clk_b 域照着选。选择信号是独热码：01 选 d0，10 选 d1。
// 过去的只有一位 pick_a，两根选择线到了 clk_b 域再译出来，它们就不可能对不上。
module sel_cross #(
    parameter int W = 8
) (
    input  logic         clk_a,
    input  logic         rst_a,
    input  logic         swap,              // clk_a 域：换到另一路
    output logic [1:0]   sel_a,
    input  logic         clk_b,
    input  logic [W-1:0] d0,
    input  logic [W-1:0] d1,
    output logic [1:0]   sel_b,
    output logic [W-1:0] y                  // clk_b 域：选出来的那一路
);
    logic pick_a, pick_b;

    always_ff @(posedge clk_a) begin
        if (rst_a)     pick_a <= 1'b0;
        else if (swap) pick_a <= ~pick_a;
    end
    assign sel_a = {pick_a, ~pick_a};

    sync2 u_sync (.clk(clk_b), .d(pick_a), .q(pick_b));

    assign sel_b = {pick_b, ~pick_b};
    assign y     = ({W{sel_b[0]}} & d0) | ({W{sel_b[1]}} & d1);
endmodule
