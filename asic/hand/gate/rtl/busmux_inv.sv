// 32 位的二选一，输出取反。只点名一只反相器，其余的让工具挑：它看不出 sn 是 s 的反，只好照着式子做
module busmux (
    input  logic [31:0] a, b,
    input  logic        s,
    output logic [31:0] y
);
    logic sn;
    sky130_fd_sc_hd__inv_8 u_inv (.A(s), .Y(sn));
    assign y = ~((a | {32{s}}) & (b | {32{sn}}));
endmodule
