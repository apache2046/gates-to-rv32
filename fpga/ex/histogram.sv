// 直方图：每种亮度的像素各来过多少个。功能是对的，可是综合出来有四千多只触发器：把它请进一块块 RAM。
module histogram (
    input  logic        clk,
    input  logic        rst,                    // 复位以后全部计数都从 0 开始
    output logic        ready,                  // 1 = 准备好了，可以送像素。复位以后可以晚一些才给 1，最多 1000 个周期；给了 1 就不许再放下
    input  logic        valid,                  // 这个周期有一个像素；可能连着来，也可能连着几个都是同一种亮度
    input  logic [7:0]  pixel,
    input  logic [7:0]  raddr,                  // 查第几格的计数。只在没有像素的时候查
    output logic [15:0] count                   // raddr 给出以后，下一个周期必须有效
);
    logic [15:0] hist [256];
    always_ff @(posedge clk)
        if (rst) begin
            for (int i = 0; i < 256; i++) hist[i] <= 16'd0;
        end else if (valid) begin
            hist[pixel] <= hist[pixel] + 16'd1;
        end
    always_ff @(posedge clk) count <= hist[raddr];
    assign ready = !rst;
endmodule
