// 故意写错的一份，用来检验测试台
module counter #(
    parameter  int MAX = 9,
    localparam int W   = $clog2(MAX + 1)        // 装下 MAX 要几位：MAX = 9 时是 4
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    output logic [W-1:0] cnt,
    output logic         wrap
);
    assign wrap = (cnt == W'(MAX));       // W'(…)：把常数的位宽定成 W，两边一样宽

    always_ff @(posedge clk) begin
        if (rst)     cnt <= '0;
        else if (wrap) cnt <= '0;
        else if (en) cnt <= cnt + 1'b1;
    end
endmodule
