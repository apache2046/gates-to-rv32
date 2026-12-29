// 让综合用上库里现成的全加器：Yosys 压缩加数时生成的 $fa，一位换成一个 fa_1
(* techmap_celltype = "$fa" *)
module _80_fa_cell (A, B, C, X, Y);
    parameter WIDTH = 1;
    input  [WIDTH-1:0] A, B, C;
    output [WIDTH-1:0] X, Y;
    genvar i;
    generate for (i = 0; i < WIDTH; i = i + 1) begin : g
        sky130_fd_sc_hd__fa_1 fa (.A(A[i]), .B(B[i]), .CIN(C[i]), .COUT(X[i]), .SUM(Y[i]));
    end endgenerate
endmodule
