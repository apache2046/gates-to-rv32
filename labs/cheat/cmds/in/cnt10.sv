// 0 到 LAST 循环的计数器，外加一条断言和一个覆盖目标，给 cnt10.sby 用
module cnt10 #(
    parameter logic [3:0] LAST = 4'd9
) (
    input  logic       clk, rst,
    output logic [3:0] n
);
    always_ff @(posedge clk)
        if (rst || n == LAST) n <= '0;
        else                  n <= n + 4'd1;

    logic seen = 1'b0;                          // 复位过没有
    always_ff @(posedge clk) seen <= seen || rst;
    always_comb if (seen) assert (n != 4'd15);  // 永远数不到 15
    always_comb cover (seen && n == 4'd13);     // 这一条走不到：最大是 9
endmodule
