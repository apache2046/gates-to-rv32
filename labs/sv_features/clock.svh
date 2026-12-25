// 断言类特性共用的时钟：上升沿在 5、15、25 …，第 k 个沿（k 从 0 数）采到的是第 k 列激励。
// 激励写成 logic [0:15] 常数，从左到右就是第 0 到第 15 拍；158 时停，正好走完 16 拍。
logic clk = 0;
int   cyc = 0;
always #5 clk = ~clk;
always @(posedge clk) cyc <= cyc + 1;
