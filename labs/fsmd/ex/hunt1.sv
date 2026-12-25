// 找错之一。每收满 8 个字节，把它们的和报出来。
//   in_valid 为 1 的周期来了一个字节 in_data；字节之间可以隔开，也可以一个接一个
//   收下第 8 个字节之后，sum_valid 高一个周期，sum 是这 8 个字节的和；第 9 个字节算下一组的第一个
//
// 现象：第一组总是对的，从第二组起就不对了。找出原因，改好它。
// 检查：make grade-hunt1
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
            end
        end
    end
endmodule
