// 练习 timer：看到 start，从下一个周期起 busy 恰好高 N 个周期，最后一个周期里 done 也是 1。
//   busy 是 1 的时候来的 start 不理。N 可以是 1 以上的任何整数；N 小于 1，展开时就要报错。
module timer #(
    parameter int N = 10
) (
    input  logic clk,
    input  logic rst,
    input  logic start,
    output logic busy,
    output logic done
);
    // 下面这几行只有 N = 10 的时候才对。改成 N 是几都对，计数器的位数也跟着 N 走
    logic [3:0] cnt;

    assign done = busy && (cnt == 4'd9);

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b0;
            cnt  <= 4'd0;
        end else if (busy) begin
            cnt <= cnt + 4'd1;
            if (done) busy <= 1'b0;
        end else if (start) begin
            busy <= 1'b1;
            cnt  <= 4'd0;
        end
    end
endmodule
