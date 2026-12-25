// 同一个使能，两种关时钟的办法：左边一只与门，右边库里的时钟门控单元（低电平锁存器 + 与门）
module gate (
    input  wire clk, en, d,
    output wire q_and, q_icg
);
    wire en_q, ck_and, ck_icg;

    sky130_fd_sc_hd__dfxtp_1  ff_en  (.CLK(clk), .D(en), .Q(en_q));           // 使能从上升沿触发器出来

    sky130_fd_sc_hd__and2_1   u_and  (.A(clk), .B(en_q), .X(ck_and));
    sky130_fd_sc_hd__dfxtp_1  ff_and (.CLK(ck_and), .D(d), .Q(q_and));

    sky130_fd_sc_hd__dlclkp_1 u_icg  (.CLK(clk), .GATE(en_q), .GCLK(ck_icg));
    sky130_fd_sc_hd__dfxtp_1  ff_icg (.CLK(ck_icg), .D(d), .Q(q_icg));
endmodule
