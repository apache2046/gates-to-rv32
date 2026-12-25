// 看门狗：软件每隔一阵子来喂一次（kick），没人喂就叫（bark = 1）
module wdt #(
    parameter int N = 24
) (
    input  logic clk,
    input  logic rst,
    input  logic kick,
    output logic bark
);
    logic [N-1:0] cnt;

    always_ff @(posedge clk) begin
        if (rst || kick) cnt <= '0;
        else             cnt <= cnt + 1'b1;
    end

    assign bark = &cnt;
endmodule
