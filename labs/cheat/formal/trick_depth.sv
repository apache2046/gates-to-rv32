// 加深 k：设计和影子各有一条 4 级的移位寄存器，走过 4 步，两边的内容才全都来自同一个输入
module trick_depth (input logic clk, d);
    logic [3:0] a = 4'd0, b = 4'd0;
    always_ff @(posedge clk) a <= {a[2:0], d};
    always_ff @(posedge clk) b <= {d, b[3:1]};
    always_ff @(posedge clk) assert (a[3] == b[0]);
endmodule
