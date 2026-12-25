// 把脉冲本身直接送进两级同步器
module pulse_sync (
    input  logic clk_a,
    input  logic rst_a,
    input  logic pulse_a,
    input  logic clk_b,
    input  logic rst_b,
    output logic pulse_b
);
    logic p_a, p_b;

    always_ff @(posedge clk_a) begin        // 过去之前先存一级，这一点是对的
        if (rst_a) p_a <= 1'b0;
        else       p_a <= pulse_a;
    end

    sync2 u_sync (.clk(clk_b), .d(p_a), .q(p_b));

    assign pulse_b = !rst_b && p_b;
endmodule
