// 两只触发器，时钟从同一个根出来：先一起走三只缓冲器，再分成两条支路，各走各的
module tree (
    input  wire clk, d,
    output wire q
);
    wire r1, r2, root, a1, ck_a, b1, ck_b, q_a, n1, n2, n3, n4;

    sky130_fd_sc_hd__clkbuf_4 c1 (.A(clk),  .X(r1));       // 共用的一段
    sky130_fd_sc_hd__clkbuf_4 c2 (.A(r1),   .X(r2));
    sky130_fd_sc_hd__clkbuf_4 c3 (.A(r2),   .X(root));
    sky130_fd_sc_hd__clkbuf_4 a_1 (.A(root), .X(a1));      // 去 ff_a 的支路
    sky130_fd_sc_hd__clkbuf_4 a_2 (.A(a1),   .X(ck_a));
    sky130_fd_sc_hd__clkbuf_4 b_1 (.A(root), .X(b1));      // 去 ff_b 的支路
    sky130_fd_sc_hd__clkbuf_4 b_2 (.A(b1),   .X(ck_b));

    sky130_fd_sc_hd__dfxtp_1 ff_a (.CLK(ck_a), .D(d), .Q(q_a));
    sky130_fd_sc_hd__inv_1   g1   (.A(q_a), .Y(n1));
    sky130_fd_sc_hd__inv_1   g2   (.A(n1),  .Y(n2));
    sky130_fd_sc_hd__inv_1   g3   (.A(n2),  .Y(n3));
    sky130_fd_sc_hd__inv_1   g4   (.A(n3),  .Y(n4));
    sky130_fd_sc_hd__dfxtp_1 ff_b (.CLK(ck_b), .D(n4), .Q(q));
endmodule
