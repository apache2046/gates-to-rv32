// 握手寄存器：在 valid / ready 通路上插一级寄存器，每个周期仍然能过一个数。
// valid 和 data 被切断了；ready 没有：in_ready 直接由 out_ready 算出来
module hsreg #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data
);
    assign in_ready = !out_valid || out_ready;     // 空着，或者里面那个正好被取走

    always_ff @(posedge clk) begin
        if (rst)           out_valid <= 1'b0;
        else if (in_ready) out_valid <= in_valid;
    end

    always_ff @(posedge clk) begin
        if (in_ready) out_data <= in_data;
    end
endmodule
