// 半精度浮点乘法器。只支持规格化数和 0：
//   输入的阶码是 0，当 0 处理；输入不能是无穷大和 NaN
//   向最近的数舍入，正好一半时取偶数
//   太大给无穷大；真值比最小的规格化数还小，给 0
module fp16mul (
    input  logic [15:0] a, b,
    output logic [15:0] y
);
    // ── 拆开：1 位符号，5 位阶码，10 位尾数 ──
    logic        sign, zero;
    logic [10:0] ma, mb;
    assign sign = a[15] ^ b[15];
    assign zero = (a[14:10] == 5'd0) || (b[14:10] == 5'd0);
    assign ma   = {1'b1, a[9:0]};                   // 补上隐含的 1
    assign mb   = {1'b1, b[9:0]};

    // ── 第一步：尾数相乘，阶码相加 ──
    logic [21:0] prod;                              // 1.x 乘 1.x，积在 1 到 4 之间
    logic        two;                               // 积达到 2
    logic signed [6:0] e;
    assign prod = ma * mb;
    assign two  = prod[21];
    assign e    = {2'b0, a[14:10]} + {2'b0, b[14:10]} - 7'd15 + {6'b0, two};   // 两个偏移去掉一个

    // ── 第二步：规格化，让最高位的 1 落在固定的位置 ──
    logic [21:0] norm;
    logic [10:0] keep, drop;
    assign norm = two ? prod : prod << 1;
    assign keep = norm[21:11];                      // 留下 11 位
    assign drop = norm[10:0];                       // 丢掉 11 位

    // ── 第三步：舍入 ──
    logic              up;
    logic [11:0]       rounded;                     // 1.111…1 加一会变成 10.000…0
    logic signed [6:0] e_out;
    assign up      = (drop > 11'h400) || (drop == 11'h400 && keep[0]);
    assign rounded = {1'b0, keep} + {11'b0, up};
    assign e_out   = e + {6'b0, rounded[11]};

    // ── 拼回去。最高位的 1 不存 ──
    logic tiny, huge;
    assign tiny = (e < 7'sd1);
    assign huge = (e_out > 7'sd30);
    assign y = {sign, (zero || tiny) ? 15'd0 : huge ? {5'd31, 10'd0} : {e_out[4:0], rounded[9:0]}};

    logic unused;
    assign unused = &{1'b0, rounded[10]};
endmodule
