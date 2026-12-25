// 三级逻辑夹在两排触发器中间。直接例化 sky130 的单元，手算和工具算的才是同一个电路
module three (
    input  wire clk, a, b, c,
    output wire y, x
);
    wire a_q, b_q, c_q, n1, n2, d;

    sky130_fd_sc_hd__dfxtp_1 ff_a (.CLK(clk), .D(a), .Q(a_q));
    sky130_fd_sc_hd__dfxtp_1 ff_b (.CLK(clk), .D(b), .Q(b_q));
    sky130_fd_sc_hd__dfxtp_1 ff_c (.CLK(clk), .D(c), .Q(c_q));

    sky130_fd_sc_hd__nand2_1 u1   (.A(a_q), .B(b_q), .Y(n1));
    sky130_fd_sc_hd__nor2_1  u2   (.A(n1), .B(c_q), .Y(n2));
    sky130_fd_sc_hd__xor2_1  u3   (.A(n2), .B(b_q), .X(d));

    sky130_fd_sc_hd__dfxtp_1 ff_y (.CLK(clk), .D(d),  .Q(y));
    sky130_fd_sc_hd__dfxtp_1 ff_x (.CLK(clk), .D(n1), .Q(x));     // n1 还要送给另一只触发器
endmodule
