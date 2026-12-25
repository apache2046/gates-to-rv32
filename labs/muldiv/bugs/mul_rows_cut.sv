// 乘法器，照竖式写：乘数的每一位管一行，从上往下一行一行地加
module mul_rows #(
    parameter int N = 8
) (
    input  logic [N-1:0]   a, b,
    output logic [2*N-1:0] p
);
    logic [2*N-1:0] row [N];        // N 行部分积
    logic [2*N-1:0] acc [N+1];      // acc[i]：前 i 行的和

    assign acc[0] = '0;
    for (genvar i = 0; i < N; i++) begin : g
        assign row[i]   = b[i] ? {{N{1'b0}}, a << i} : '0;
        assign acc[i+1] = acc[i] + row[i];
    end
    assign p = acc[N];
endmodule
