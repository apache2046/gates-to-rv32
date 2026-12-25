// 比较两小块图像：中间那级寄存器挪到加法之前。第一段只求四个绝对值，第二段把它们加起来，再和门限比
module balance (
    input  logic        clk,
    input  logic        rst,
    input  logic        in_valid,
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [9:0]  limit,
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

    // 第一段：四个绝对值
    logic [31:0] d;
    always_comb begin
        for (int i = 0; i < 4; i++) begin
            if (a1[8*i +: 8] > b1[8*i +: 8]) d[8*i +: 8] = a1[8*i +: 8] - b1[8*i +: 8];
            else                             d[8*i +: 8] = b1[8*i +: 8] - a1[8*i +: 8];
        end
    end

    // 中间的寄存器：现在存的是四个 8 位数，不再是一个 10 位数。limit 还是陪着走一级
    logic        v2;
    logic [31:0] d2;
    logic [9:0]  lim2;
    always_ff @(posedge clk) begin
        d2   <= d;
        lim2 <= lim1;
    end

    // 第二段：两两相加，再加一次，然后比较
    logic [9:0] s;
    always_comb s = (10'(d2[7:0]) + 10'(d2[15:8])) + (10'(d2[23:16]) + 10'(d2[31:24]));
    always_ff @(posedge clk) begin
        sad   <= s;
        match <= (s <= lim2);
    end

    always_ff @(posedge clk) begin
        if (rst) {v1, v2, out_valid} <= '0;
        else     {v1, v2, out_valid} <= {in_valid, v1, v2};
    end
endmodule
