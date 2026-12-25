// 乘法器，压缩树：N 行部分积同时准备好，压成两行，最后只做一次真正的加法
module mul_tree #(
    parameter int N = 8
) (
    input  logic [N-1:0]   a, b,
    output logic [2*N-1:0] p
);
    logic [N-1:0][2*N-1:0] row;
    logic [2*N-1:0]        s, c;

    for (genvar i = 0; i < N; i++) begin : g
        assign row[i] = b[i] ? {{N{1'b0}}, a} << i : '0;
    end

    csa_tree #(.R(N), .W(2*N)) u_tree (.rows(row), .s(s), .c(c));
    assign p = s + c;
endmodule
