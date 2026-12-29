// 点了名的全加器，综合工具不会再化简。所以有一个输入是常数、或者两个输入接在同一根线上的，换回式子；其余的原样不动
module sky130_fd_sc_hd__fa_1 (A, B, CIN, COUT, SUM);
    input  A, B, CIN;
    output COUT, SUM;
    parameter _TECHMAP_CONSTMSK_A_   = 0;           // 这几个参数由 techmap 填：哪只脚是常数
    parameter _TECHMAP_CONSTMSK_B_   = 0;
    parameter _TECHMAP_CONSTMSK_CIN_ = 0;
    parameter _TECHMAP_BITS_CONNMAP_ = 1;           // 每只脚接的线的编号，编号相同就是同一根线
    localparam W = _TECHMAP_BITS_CONNMAP_;
    parameter [W-1:0] _TECHMAP_CONNMAP_A_   = 0;
    parameter [W-1:0] _TECHMAP_CONNMAP_B_   = 0;
    parameter [W-1:0] _TECHMAP_CONNMAP_CIN_ = 0;

    localparam some_const = _TECHMAP_CONSTMSK_A_ || _TECHMAP_CONSTMSK_B_ || _TECHMAP_CONSTMSK_CIN_;
    localparam some_equal = _TECHMAP_CONNMAP_A_ == _TECHMAP_CONNMAP_B_
                         || _TECHMAP_CONNMAP_A_ == _TECHMAP_CONNMAP_CIN_
                         || _TECHMAP_CONNMAP_B_ == _TECHMAP_CONNMAP_CIN_;
    wire _TECHMAP_FAIL_ = !(some_const || some_equal);      // 1：这一个不换
    assign COUT = (A & B) | (CIN & (A ^ B));
    assign SUM  = A ^ B ^ CIN;
endmodule
