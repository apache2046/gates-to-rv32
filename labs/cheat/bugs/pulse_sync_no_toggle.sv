// 故意写错的一份，用来检验测试台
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
        else              toggle <= pulse_a;
    end

    always_ff @(posedge clk_b) begin
        if (rst_b) ff <= '0;
        else       ff <= {ff[1:0], toggle};
    end

    assign pulse_b = ff[1] & ~ff[2];
endmodule
