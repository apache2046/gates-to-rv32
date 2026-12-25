// 找错之一，改好的版本：收下第 8 个字节的时候，acc 要清零，留给下一组
module hunt1 (
    input  logic        clk,
    input  logic        rst,
    input  logic        in_valid,
    input  logic [7:0]  in_data,
    output logic        sum_valid,
    output logic [10:0] sum
);
    logic [2:0]  cnt;                       // 这一组收了几个
    logic [10:0] acc;                       // 加到现在的和

    always_ff @(posedge clk) begin
        sum_valid <= 1'b0;
        if (rst) begin
            cnt <= 3'd0;
            acc <= 11'd0;
            sum <= 11'd0;
        end else if (in_valid) begin
            acc <= acc + {3'd0, in_data};
            cnt <= cnt + 3'd1;
            if (cnt == 3'd7) begin          // 这是第 8 个
                sum       <= acc + {3'd0, in_data};
                sum_valid <= 1'b1;
                acc       <= 11'd0;         // 写在上面那句的后面，才盖得过它
            end
        end
    end
endmodule
