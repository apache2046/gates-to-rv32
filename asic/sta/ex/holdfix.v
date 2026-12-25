// 练习 holdfix：ff_a 直接接到 ff_b，可是 ff_b 的时钟多走了五只缓冲器，晚到了一截，保持时间过不了。
// 时钟树不许动。在两只触发器之间的数据线上插延迟单元，让三个工艺角都满足；时钟周期是 1.0 ns，插多了建立时间又不够。
//
// 可以用的单元，引脚都是 .A（输入）和 .X（输出）；延迟是典型角的大致数：
//     sky130_fd_sc_hd__buf_1            0.09 ns
//     sky130_fd_sc_hd__dlygate4sd1_1    0.2 ns
//     sky130_fd_sc_hd__dlygate4sd3_1    0.55 ns
module holdfix (
    input  wire clk, d,
    output wire q
);
    wire ck_a, t1, t2, t3, t4, ck_b, q_a, d_b;

    // 时钟树：不要改
    sky130_fd_sc_hd__clkbuf_4 c0 (.A(clk),  .X(ck_a));
    sky130_fd_sc_hd__clkbuf_4 c1 (.A(ck_a), .X(t1));
    sky130_fd_sc_hd__clkbuf_4 c2 (.A(t1),   .X(t2));
    sky130_fd_sc_hd__clkbuf_4 c3 (.A(t2),   .X(t3));
    sky130_fd_sc_hd__clkbuf_4 c4 (.A(t3),   .X(t4));
    sky130_fd_sc_hd__clkbuf_4 c5 (.A(t4),   .X(ck_b));

    sky130_fd_sc_hd__dfxtp_1 ff_a (.CLK(ck_a), .D(d),   .Q(q_a));

    // 数据线：现在是直通的，改这里
    assign d_b = q_a;

    sky130_fd_sc_hd__dfxtp_1 ff_b (.CLK(ck_b), .D(d_b), .Q(q));
endmodule
