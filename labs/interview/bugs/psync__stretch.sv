// 练习 psync 的一份错误答案，用来检验测试台：make ex-psync DUT=bugs/psync__stretch.sv
module psync (
    input  logic clk_a,
    input  logic rst_a,
    input  logic pulse_a,
    input  logic clk_b,
    input  logic rst_b,
    output logic pulse_b
);
    logic [2:0] sh;
    logic       wide;
    always_ff @(posedge clk_a) begin
        if (rst_a) begin
            sh   <= '0;
            wide <= 1'b0;
        end else begin
            sh   <= {sh[1:0], pulse_a};
            wide <= pulse_a | (|sh);
        end
    end
    logic m, s, s_prev;
    always_ff @(posedge clk_b) begin
        if (rst_b) begin
            m      <= 1'b0;
            s      <= 1'b0;
            s_prev <= 1'b0;
        end else begin
            m      <= wide;
            s      <= m;
            s_prev <= s;
        end
    end
    assign pulse_b = s && !s_prev;
endmodule
