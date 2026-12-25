// 工具：Icarus
// 现象：不认
// 说明：`unique if`、`priority if`
// 改法：用 `unique case (1'b1)`，或者普通的 `if`
module t;
    logic [1:0] s = 2'd1;
    logic [3:0] y;
    always_comb begin
        y = 4'd0;
        unique if (s == 2'd0) y = 4'd1;
        else if (s == 2'd1)   y = 4'd2;
    end
    initial #1 if (y == 4'd2) $display("PASS");
endmodule
