// 错误的做法：把脉冲本身直接送进两级同步器。
// 对面的时钟慢，脉冲落在两个时钟沿之间就丢了；对面的时钟快，一个脉冲会被看到好几拍。
module pulse_sync (
    input  logic clk_a,
    input  logic rst_a,
    input  logic pulse_a,
    input  logic clk_b,
    input  logic rst_b,
    output logic pulse_b
);
    logic p_a, p_b;

    always_ff @(posedge clk_a) begin        // 过桥之前先存一拍，这一点是对的
        if (rst_a) p_a <= 1'b0;
        else       p_a <= pulse_a;
    end

    sync2 u_sync (.clk(clk_b), .d(p_a), .q(p_b));

    assign pulse_b = !rst_b && p_b;
endmodule
