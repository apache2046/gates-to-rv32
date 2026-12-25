// 乘法器的等价检查：手写的阵列乘法器，和一个乘号，结果总是一样吗？
//   ARRAY = 1   进位保存：每一行用一排全加器压缩，进位留给下一行，最后才真正加一次。
//               真实的乘法器就是这样搭的
//   ARRAY = 0   一行一行移位相加，写法和纸上的竖式一样
module mul_eq #(
    parameter int N     = 8,
    parameter bit ARRAY = 1'b1
) (
    input logic [N-1:0] a, b
);
    logic [2*N-1:0] y;

    if (ARRAY) begin : g_array
        logic [2*N-1:0] s [N+1], c [N+1];
        assign s[0] = '0;
        assign c[0] = '0;
        for (genvar i = 0; i < N; i++) begin : g_row
            logic [2*N-1:0] row;
            assign row    = b[i] ? ((2*N)'(a) << i) : '0;
            assign s[i+1] = s[i] ^ c[i] ^ row;
            assign c[i+1] = ((s[i] & c[i]) | (s[i] & row) | (c[i] & row)) << 1;
        end
        assign y = s[N] + c[N];
    end else begin : g_shift
        logic [2*N-1:0] sum [N+1];
        assign sum[0] = '0;
        for (genvar i = 0; i < N; i++) begin : g_row
            assign sum[i+1] = sum[i] + (b[i] ? ((2*N)'(a) << i) : '0);
        end
        assign y = sum[N];
    end

    always_comb a_same: assert (y == (2*N)'(a) * (2*N)'(b));
endmodule
