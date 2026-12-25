// 视频压缩里常做的一件事：比较两小块图像有多像。四个像素各自求差的绝对值，加起来，再和门限比。
// 加出来的总数 sad 越小越像；不超过门限 limit 就算“像”，match = 1。
//
// 现在是两段流水，功能全对，但切偏了：绝对值和加法全挤在第一段，第二段只有一次比较。
// 请挪动中间那一级寄存器，让两段差不多长。要求：
//   1. 结果仍然隔 3 个上升沿出来，不许多加一级；端口不许改
//   2. 最高频率的中位数不低于 110 MHz（现在是 90 上下）
module balance (
    input  logic        clk,
    input  logic        rst,
    input  logic        in_valid,
    input  logic [31:0] a,                  // 四个 8 位像素
    input  logic [31:0] b,
    input  logic [9:0]  limit,              // 门限，跟着每一组数据一起来，可能每组都不同
    output logic        out_valid,
    output logic [9:0]  sad,
    output logic        match
);
    // 输入寄存器
    logic        v1;
    logic [31:0] a1, b1;
    logic [9:0]  lim1;
    always_ff @(posedge clk) begin
        a1   <= a;
        b1   <= b;
        lim1 <= limit;
    end

    // 第一段：四个绝对值，加成一个数
    logic [31:0] d;
    logic [9:0]  s;
    always_comb begin
        for (int i = 0; i < 4; i++) begin
            if (a1[8*i +: 8] > b1[8*i +: 8]) d[8*i +: 8] = a1[8*i +: 8] - b1[8*i +: 8];
            else                             d[8*i +: 8] = b1[8*i +: 8] - a1[8*i +: 8];
        end
        s = ((10'(d[7:0]) + 10'(d[15:8])) + 10'(d[23:16])) + 10'(d[31:24]);
    end

    // 中间的寄存器
    logic       v2;
    logic [9:0] s2, lim2;
    always_ff @(posedge clk) begin
        s2   <= s;
        lim2 <= lim1;
    end

    // 第二段：比较
    always_ff @(posedge clk) begin
        sad   <= s2;
        match <= (s2 <= lim2);
    end

    always_ff @(posedge clk) begin
        if (rst) {v1, v2, out_valid} <= '0;
        else     {v1, v2, out_valid} <= {in_valid, v1, v2};
    end
endmodule
