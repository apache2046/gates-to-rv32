// 只会做一件事的电路：把 1 到 N 加起来。没有程序，也没有指令，要做别的事就得重新画
module sum_fixed #(
    parameter logic [7:0] N = 8'd10
) (
    input  logic       clk,
    input  logic       rst,
    output logic       done,
    output logic [7:0] sum
);
    logic [7:0] i;                      // 正在加的数

    always_ff @(posedge clk) begin
        if (rst) begin
            i    <= 8'd1;
            sum  <= 8'd0;
            done <= 1'b0;
        end else if (!done) begin
            sum  <= sum + i;
            i    <= i + 8'd1;
            done <= (i == N);
        end
    end
endmodule
