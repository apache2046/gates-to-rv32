// 直方图：每种亮度的像素各来过多少个。一块块 RAM，每个像素分两拍：先读，再加一写回。
module histogram (
    input  logic        clk,
    input  logic        rst,                    // 复位以后全部计数都从 0 开始
    output logic        ready,                  // 1 = 准备好了，可以送像素。复位以后可以晚一些才给 1，最多 1000 个周期；给了 1 就不许再放下
    input  logic        valid,                  // 这个周期有一个像素；可能连着来，也可能连着几个都是同一种亮度
    input  logic [7:0]  pixel,
    input  logic [7:0]  raddr,                  // 查第几格的计数。只在没有像素的时候查
    output logic [15:0] count                   // raddr 给出以后，下一个周期必须有效
);
    (* no_rw_check *) logic [15:0] hist [256];  // 读写撞上同一格的时候，下面自己处理
    logic        clearing;                      // 块 RAM 没有“全部清零”这回事：复位以后一格一格写 0
    logic [7:0]  clr;
    logic        v1, v2;                        // 1 = 第 1 拍（数刚读出来）有像素，2 = 上一个周期写过
    logic [7:0]  a1, a2;
    logic [15:0] rd, d2, old, inc;

    assign ready = !clearing;
    assign old   = (v2 && a2 == a1) ? d2 : rd;  // 上个周期刚写过这一格：用刚写的
    assign inc   = old + 16'd1;
    assign count = rd;

    always_ff @(posedge clk) begin
        if (clearing || v1) hist[clearing ? clr : a1] <= clearing ? 16'd0 : inc;
        rd <= hist[valid ? pixel : raddr];
        a1 <= pixel;
        a2 <= a1;
        d2 <= inc;
        if (rst) begin
            clearing <= 1'b1;
            clr      <= 8'd0;
            v1       <= 1'b0;
            v2       <= 1'b0;
        end else begin
            if (clearing) clr <= clr + 8'd1;
            if (clr == 8'hff) clearing <= 1'b0;
            v1 <= valid && ready;
            v2 <= v1;
        end
    end
endmodule
