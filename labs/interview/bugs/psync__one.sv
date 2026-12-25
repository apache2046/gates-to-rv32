// 练习 psync 的一份错误答案，用来检验测试台：make ex-psync DUT=bugs/psync__one.sv
module psync (
    input  logic clk_a,
    input  logic rst_a,
    input  logic pulse_a,
    input  logic clk_b,
    input  logic rst_b,
    output logic pulse_b
);
    logic tog, s, s_prev;
    always_ff @(posedge clk_a) begin
        if (rst_a)        tog <= 1'b0;
        else if (pulse_a) tog <= !tog;
    end
    always_ff @(posedge clk_b) begin
        if (rst_b) begin
            s      <= 1'b0;
            s_prev <= 1'b0;
        end else begin
            s      <= tog;
            s_prev <= s;
        end
    end
    assign pulse_b = (s != s_prev);
endmodule
