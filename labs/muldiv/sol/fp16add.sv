// 参考答案：半精度浮点加法，两个数同号。只支持规格化数和 0，向偶舍入，太大给无穷大
module fp16add (
    input  logic [15:0] a, b,
    output logic [15:0] y
);
    // ── 大的放 hi，小的放 lo。同号的浮点数，去掉符号位直接当整数比就行 ──
    logic [15:0] hi, lo;
    assign {hi, lo} = (a[14:0] >= b[14:0]) ? {a, b} : {b, a};

    // ── 第一步：对阶。小的那个右移，移出去的位要记得里面有没有 1 ──
    logic [4:0]  far;
    logic        lo_zero;
    logic [23:0] mh, ml, al;                // 11 位尾数，右边多留 13 位
    assign far     = hi[14:10] - lo[14:10];
    assign lo_zero = (lo[14:10] == 5'd0);
    assign mh      = {1'b1, hi[9:0], 13'd0};
    assign ml      = lo_zero ? 24'd0 : {1'b1, lo[9:0], 13'd0};
    // 移出 13 位以外，只剩“它不是 0”这一点信息，记在最低位
    assign al      = (far <= 5'd13) ? ml >> far : {23'd0, ~lo_zero};

    // ── 第二步：相加。同号相加最多进一位 ──
    logic [24:0] sum, norm;
    assign sum  = {1'b0, mh} + {1'b0, al};
    assign norm = sum[24] ? sum : sum << 1;

    // ── 第三步：规格化以后舍入 ──
    logic [10:0] keep;
    logic [13:0] drop;
    logic [11:0] rounded;
    logic        up;
    logic [5:0]  e;
    assign {keep, drop} = norm;
    assign up      = (drop > 14'h2000) || (drop == 14'h2000 && keep[0]);
    assign rounded = {1'b0, keep} + {11'd0, up};
    assign e       = {1'b0, hi[14:10]} + {5'd0, sum[24]} + {5'd0, rounded[11]};

    always_comb begin
        if (hi[14:10] == 5'd0) y = {hi[15], 15'd0};             // 两个都是 0
        else if (e > 6'd30)    y = {hi[15], 5'd31, 10'd0};
        else                   y = {hi[15], e[4:0], rounded[9:0]};
    end

    logic unused;
    assign unused = &{1'b0, rounded[10], lo[15]};
endmodule
