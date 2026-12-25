// 32 位数据的纠错码，一个字存成 39 位：错一位能改正，错两位能报告（SECDED）。
//
//   每一位有一个号码。1、2、4、8、16、32 号坐校验，0 号坐总校验，其余 32 个号码从小到大坐数据。
//   第 j 组是号码写成二进制时第 j 位为 1 的那些位，下面六个常数就是六组的名单。

// 六组各算一次奇偶。码字没有错时六个都是 0；错了一位，六个拼起来正好是它的号码
module secded_sum (
    input  logic [38:0] c,
    output logic [5:0]  s
);
    assign s[0] = ^(c & 39'h2a_aaaa_aaaa);      // 1、3、5、7 …
    assign s[1] = ^(c & 39'h4c_cccc_cccc);      // 2、3、6、7 …
    assign s[2] = ^(c & 39'h70_f0f0_f0f0);      // 4 – 7、12 – 15 …
    assign s[3] = ^(c & 39'h00_ff00_ff00);      // 8 – 15、24 – 31
    assign s[4] = ^(c & 39'h00_ffff_0000);      // 16 – 31
    assign s[5] = ^(c & 39'h7f_0000_0000);      // 32 – 38
endmodule

module secded_enc (
    input  logic [31:0] d,
    output logic [38:0] c
);
    logic [38:0] seat;          // 数据先入座，七个校验的位子空着
    logic [5:0]  p;

    assign seat = {d[31:26], 1'b0, d[25:11], 1'b0, d[10:4], 1'b0, d[3:1], 1'b0, d[0], 2'b00, 1'b0};
    secded_sum u_sum (.c(seat), .s(p));
    assign c    = {d[31:26], p[5], d[25:11], p[4], d[10:4], p[3], d[3:1], p[2], d[0], p[1:0], ^{d, p}};
endmodule

module secded_dec (
    input  logic [38:0] c,
    output logic [31:0] d,
    output logic        fixed,          // 错了一位，d 已经改正
    output logic        bad             // 错了两位（或者更多），d 不能用
);
    logic [5:0]  s;
    logic        odd;
    /* verilator lint_off UNUSEDSIGNAL */               // 校验位翻回来之后没有人要
    logic [38:0] r;
    /* verilator lint_on UNUSEDSIGNAL */

    secded_sum u_sum (.c(c), .s(s));
    assign odd   = ^c;                                  // 39 位里 1 的个数是奇数

    assign fixed = odd && (s < 6'd39);                  // 错一位：s 是它的号码，0 就是总校验自己
    assign bad   = odd ? (s >= 6'd39) : (s != 6'd0);    // 总数对、分组不对：错了两位，s 不是谁的号码
    assign r     = c ^ ({38'd0, fixed} << s);           // 把第 s 位翻回来
    assign d     = {r[38:33], r[31:17], r[15:9], r[7:5], r[3]};
endmodule
