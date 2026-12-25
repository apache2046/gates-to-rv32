// 把前缀加法器和直接写 + 的结果放在一起比：ok 对所有输入都是 1，就说明两者完全相同
module ks_miter #(
    parameter int W = 32
) (
    input  logic [W-1:0] a,
    input  logic [W-1:0] b,
    input  logic         cin,
    output logic         ok
);
    logic [W-1:0] s;
    logic         cout;
    add_ks #(.W(W)) dut (.a, .b, .cin, .s, .cout);

    assign ok = {cout, s} == {1'b0, a} + {1'b0, b} + (W+1)'(cin);
endmodule
