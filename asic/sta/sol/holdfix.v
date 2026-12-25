// 练习 holdfix 的参考答案：两只 dlygate4sd1_1
module holdfix (
    input  wire clk, d,
    output wire q
);
    wire ck_a, t1, t2, t3, t4, ck_b, q_a, m, d_b;

    // 时钟树：不要改
    sky130_fd_sc_hd__clkbuf_4 c0 (.A(clk),  .X(ck_a));
    sky130_fd_sc_hd__clkbuf_4 c1 (.A(ck_a), .X(t1));
    sky130_fd_sc_hd__clkbuf_4 c2 (.A(t1),   .X(t2));
    sky130_fd_sc_hd__clkbuf_4 c3 (.A(t2),   .X(t3));
    sky130_fd_sc_hd__clkbuf_4 c4 (.A(t3),   .X(t4));
    sky130_fd_sc_hd__clkbuf_4 c5 (.A(t4),   .X(ck_b));

    sky130_fd_sc_hd__dfxtp_1 ff_a (.CLK(ck_a), .D(d),   .Q(q_a));

    sky130_fd_sc_hd__dlygate4sd1_1 h1 (.A(q_a), .X(m));
    sky130_fd_sc_hd__dlygate4sd1_1 h2 (.A(m),   .X(d_b));

    sky130_fd_sc_hd__dfxtp_1 ff_b (.CLK(ck_b), .D(d_b), .Q(q));
endmodule
