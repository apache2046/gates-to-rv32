// 工具：Icarus
// 现象：不认
// 说明：`case (…) inside`、`x inside {…}`。Yosys 自带的前端也不认
// 改法：`casez`，不关心的位写 `?`；范围写成两个比较
module t;
    logic [3:0] x = 4'b0100;
    logic [1:0] y;
    always_comb case (x) inside
        4'b1???:  y = 2'd3;
        4'b01??:  y = 2'd2;
        default:  y = 2'd0;
    endcase
    initial #1 if (y == 2'd2) $display("PASS");
endmodule
