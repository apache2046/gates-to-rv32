// 另一种切法：第一段求绝对值，再两两加一次；第二段做最后一次加法和比较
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
    logic        v1, v2;
    logic [31:0] a1, b1, d;
    logic [8:0]  t0, t1, t0_2, t1_2;
    logic [9:0]  lim1, lim2, s;

    always_ff @(posedge clk) begin
        a1   <= a;
        b1   <= b;
        lim1 <= limit;
    end

    always_comb begin
        for (int i = 0; i < 4; i++) begin
            if (a1[8*i +: 8] > b1[8*i +: 8]) d[8*i +: 8] = a1[8*i +: 8] - b1[8*i +: 8];
            else                             d[8*i +: 8] = b1[8*i +: 8] - a1[8*i +: 8];
        end
        t0 = 9'(d[7:0])   + 9'(d[15:8]);
        t1 = 9'(d[23:16]) + 9'(d[31:24]);
    end

    always_ff @(posedge clk) begin
        t0_2 <= t0;
        t1_2 <= t1;
        lim2 <= lim1;
    end

    always_comb s = 10'(t0_2) + 10'(t1_2);
    always_ff @(posedge clk) begin
        sad   <= s;
        match <= (s <= lim2);
    end

    always_ff @(posedge clk) begin
        if (rst) {v1, v2, out_valid} <= '0;
        else     {v1, v2, out_valid} <= {in_valid, v1, v2};
    end
endmodule
