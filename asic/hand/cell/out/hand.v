// 自己画的单元的仿真模型
`timescale 1ns/1ps
module hand__nand2_1 (input A, input B, output Y);
    assign Y = ~(A & B);
    specify (A => Y) = (0, 0); (B => Y) = (0, 0); endspecify
endmodule

// 四个字、一位：W 高的时候写进去，RA、RB 各选一个字读出来。ZA 是反相的，ZB 不反相；没有选中任何一个字时两根位线都不驱动
module hand__rf4r2_1 (D, DN, W0, RA0, RAN0, RB0, RBN0, W1, RA1, RAN1, RB1, RBN1, W2, RA2, RAN2, RB2, RBN2, W3, RA3, RAN3, RB3, RBN3, ZA, ZB);
    input D, DN, W0, RA0, RAN0, RB0, RBN0, W1, RA1, RAN1, RB1, RBN1, W2, RA2, RAN2, RB2, RBN2, W3, RA3, RAN3, RB3, RBN3;
    output ZA, ZB;
    reg [3:0] q;
    reg bad0, bad1, bad2, bad3;                             // 数据在写脉冲关上的前后动了，或者脉冲太窄：仿真器把它翻一下（不许写成向量的一位）
    wire [3:0] w = {W3, W2, W1, W0}, ra = {RA3, RA2, RA1, RA0}, ran = {RAN3, RAN2, RAN1, RAN0}, rb = {RB3, RB2, RB1, RB0}, rbn = {RBN3, RBN2, RBN1, RBN0};
    wire good = D ^ DN;
    genvar k;
    generate
        for (k = 0; k < 4; k = k + 1) begin : word
            always @(w[k] or D or DN) if (w[k]) q[k] = good ? D : 1'bx;
            bufif1 (ZA, ra[k] === !ran[k] ? !q[k] : 1'bx, ra[k] || !ran[k]);
            bufif1 (ZB, rb[k] === !rbn[k] ? q[k] : 1'bx, rb[k] || !rbn[k]);
        end
    endgenerate
`ifndef SYNTHESIS
    always @(bad0) q[0] = 1'bx;
    always @(bad1) q[1] = 1'bx;
    always @(bad2) q[2] = 1'bx;
    always @(bad3) q[3] = 1'bx;
`endif
    specify                                                 // 延迟由 SDF 填
        (D => ZA) = (0, 0); (DN => ZA) = (0, 0); (D => ZB) = (0, 0); (DN => ZB) = (0, 0);
        (W0 => ZA) = (0, 0); (W1 => ZA) = (0, 0); (W2 => ZA) = (0, 0); (W3 => ZA) = (0, 0);
        (W0 => ZB) = (0, 0); (W1 => ZB) = (0, 0); (W2 => ZB) = (0, 0); (W3 => ZB) = (0, 0);
        (RA0 => ZA) = (0, 0, 0, 0, 0, 0); (RA1 => ZA) = (0, 0, 0, 0, 0, 0); (RA2 => ZA) = (0, 0, 0, 0, 0, 0); (RA3 => ZA) = (0, 0, 0, 0, 0, 0);
        (RAN0 => ZA) = (0, 0, 0, 0, 0, 0); (RAN1 => ZA) = (0, 0, 0, 0, 0, 0); (RAN2 => ZA) = (0, 0, 0, 0, 0, 0); (RAN3 => ZA) = (0, 0, 0, 0, 0, 0);
        (RB0 => ZB) = (0, 0, 0, 0, 0, 0); (RB1 => ZB) = (0, 0, 0, 0, 0, 0); (RB2 => ZB) = (0, 0, 0, 0, 0, 0); (RB3 => ZB) = (0, 0, 0, 0, 0, 0);
        (RBN0 => ZB) = (0, 0, 0, 0, 0, 0); (RBN1 => ZB) = (0, 0, 0, 0, 0, 0); (RBN2 => ZB) = (0, 0, 0, 0, 0, 0); (RBN3 => ZB) = (0, 0, 0, 0, 0, 0);
        $setuphold(negedge W0, posedge D, 0, 0, bad0); $setuphold(negedge W0, negedge D, 0, 0, bad0); $setuphold(negedge W0, posedge DN, 0, 0, bad0); $setuphold(negedge W0, negedge DN, 0, 0, bad0); $width(posedge W0, 0, 0, bad0);
        $setuphold(negedge W1, posedge D, 0, 0, bad1); $setuphold(negedge W1, negedge D, 0, 0, bad1); $setuphold(negedge W1, posedge DN, 0, 0, bad1); $setuphold(negedge W1, negedge DN, 0, 0, bad1); $width(posedge W1, 0, 0, bad1);
        $setuphold(negedge W2, posedge D, 0, 0, bad2); $setuphold(negedge W2, negedge D, 0, 0, bad2); $setuphold(negedge W2, posedge DN, 0, 0, bad2); $setuphold(negedge W2, negedge DN, 0, 0, bad2); $width(posedge W2, 0, 0, bad2);
        $setuphold(negedge W3, posedge D, 0, 0, bad3); $setuphold(negedge W3, negedge D, 0, 0, bad3); $setuphold(negedge W3, posedge DN, 0, 0, bad3); $setuphold(negedge W3, negedge DN, 0, 0, bad3); $width(posedge W3, 0, 0, bad3);
    endspecify
endmodule

// 全加器，进位和“和”都是反相的
module hand__fan_1 (input A, input B, input CI, output CON, output SN);
    assign CON = ~((A & B) | (CI & (A | B)));
    assign SN = ~(A ^ B ^ CI);
    specify (A => CON) = (0, 0); (B => CON) = (0, 0); (CI => CON) = (0, 0); (A => SN) = (0, 0); (B => SN) = (0, 0); (CI => SN) = (0, 0); endspecify
endmodule

module hand__a22oi_1 (input A1, input A2, input B1, input B2, output Y);
    assign Y = ~((A1&A2)|(B1&B2));
    specify (A1 => Y) = (0, 0); (A2 => Y) = (0, 0); (B1 => Y) = (0, 0); (B2 => Y) = (0, 0); endspecify
endmodule

module hand__a211oi_1 (input A1, input A2, input B1, input C1, output Y);
    assign Y = ~((A1&A2)|B1|C1);
    specify (A1 => Y) = (0, 0); (A2 => Y) = (0, 0); (B1 => Y) = (0, 0); (C1 => Y) = (0, 0); endspecify
endmodule

module hand__o211ai_1 (input A1, input A2, input B1, input C1, output Y);
    assign Y = ~((A1|A2)&B1&C1);
    specify (A1 => Y) = (0, 0); (A2 => Y) = (0, 0); (B1 => Y) = (0, 0); (C1 => Y) = (0, 0); endspecify
endmodule

module hand__o31ai_1 (input A1, input A2, input A3, input B1, output Y);
    assign Y = ~((A1|A2|A3)&B1);
    specify (A1 => Y) = (0, 0); (A2 => Y) = (0, 0); (A3 => Y) = (0, 0); (B1 => Y) = (0, 0); endspecify
endmodule
