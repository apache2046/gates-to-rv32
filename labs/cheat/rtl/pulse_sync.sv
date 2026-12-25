// 脉冲过时钟域：先换成“翻转一次”的电平，电平同步过去，再从翻转里还原出脉冲。
// 两个脉冲要隔开：至少隔目的时钟的 3 个周期，挨得太近会丢
module pulse_sync (
    input  logic clk_a,
    input  logic rst_a,
    input  logic pulse_a,                       // clk_a 域，宽一个周期
    input  logic clk_b,
    input  logic rst_b,
    output logic pulse_b                        // clk_b 域，宽一个周期
);
    logic       toggle;
    logic [2:0] ff;                             // 前两级同步，第三级用来比较

    always_ff @(posedge clk_a) begin
        if (rst_a)        toggle <= 1'b0;
        else if (pulse_a) toggle <= ~toggle;
    end

    always_ff @(posedge clk_b) begin
        if (rst_b) ff <= '0;
        else       ff <= {ff[1:0], toggle};
    end

    assign pulse_b = ff[2] ^ ff[1];
endmodule
