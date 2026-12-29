// 让综合用库里的全加器做加法：每个 $alu（加、减、比大小都会变成它）换成一串 fa_1，行波进位
(* techmap_celltype = "$alu" *)
module _80_alu_rca (A, B, CI, BI, X, Y, CO);
    parameter A_SIGNED = 0;
    parameter B_SIGNED = 0;
    parameter A_WIDTH = 1;
    parameter B_WIDTH = 1;
    parameter Y_WIDTH = 1;
    (* force_downto *) input [A_WIDTH-1:0] A;
    (* force_downto *) input [B_WIDTH-1:0] B;
    (* force_downto *) output [Y_WIDTH-1:0] X, Y, CO;
    input CI, BI;
    (* force_downto *) wire [Y_WIDTH-1:0] aa, b0, bb;
    \$pos #(.A_SIGNED(A_SIGNED), .A_WIDTH(A_WIDTH), .Y_WIDTH(Y_WIDTH)) pa (.A(A), .Y(aa));
    \$pos #(.A_SIGNED(B_SIGNED), .A_WIDTH(B_WIDTH), .Y_WIDTH(Y_WIDTH)) pb (.A(B), .Y(b0));
    assign bb = BI ? ~b0 : b0;
    assign X  = aa ^ bb;
    wire [Y_WIDTH:0] c;
    assign c[0] = CI;
    assign CO   = c[Y_WIDTH:1];
    genvar i;
    generate for (i = 0; i < Y_WIDTH; i = i + 1) begin : g
        sky130_fd_sc_hd__fa_1 fa (.A(aa[i]), .B(bb[i]), .CIN(c[i]), .COUT(c[i+1]), .SUM(Y[i]));
    end endgenerate
endmodule
