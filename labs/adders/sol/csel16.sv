// 参考答案：16 位选择进位，从低到高每组 2、3、3、4、4 位
module selgroup #(                          // 一组：两种进位各算一遍，再由真的进位来选
    parameter int K = 4
) (
    input  logic [K-1:0] a, b,
    input  logic         cin,
    output logic [K-1:0] sum,
    output logic         cout
);
    logic [K-1:0] s0, s1;
    logic         c0, c1;
    ripple #(.N(K)) if0 (.a(a), .b(b), .cin(1'b0), .sum(s0), .cout(c0));
    ripple #(.N(K)) if1 (.a(a), .b(b), .cin(1'b1), .sum(s1), .cout(c1));
    assign sum  = cin ? s1 : s0;
    assign cout = cin ? c1 : c0;
endmodule

module csel16 (
    input  logic [15:0] a, b,
    input  logic        cin,
    output logic [15:0] sum,
    output logic        cout
);
    logic c2, c5, c8, c12;                  // 进入每一组的进位，数字是这一组的最低位
    ripple   #(.N(2)) g0 (.a(a[1:0]), .b(b[1:0]), .cin(cin),
                          .sum(sum[1:0]), .cout(c2));
    selgroup #(.K(3)) g1 (.a(a[4:2]), .b(b[4:2]), .cin(c2),
                          .sum(sum[4:2]), .cout(c5));
    selgroup #(.K(3)) g2 (.a(a[7:5]), .b(b[7:5]), .cin(c5),
                          .sum(sum[7:5]), .cout(c8));
    selgroup #(.K(4)) g3 (.a(a[11:8]), .b(b[11:8]), .cin(c8),
                          .sum(sum[11:8]), .cout(c12));
    selgroup #(.K(4)) g4 (.a(a[15:12]), .b(b[15:12]), .cin(c12),
                          .sum(sum[15:12]), .cout(cout));
endmodule
