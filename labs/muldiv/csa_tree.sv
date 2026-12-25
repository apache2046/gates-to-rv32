// 压缩树：把 R 行数压成两行，和不变（超出 W 位的进位丢掉）。
// 每一层三行一组，每组变成两行；凑不满三行的直接到下一层。剩两行就停
module csa_tree #(
    parameter int R = 8,            // 行数，至少 2
    parameter int W = 16            // 每行几位
) (
    input  logic [R-1:0][W-1:0] rows,
    output logic [W-1:0]        s, c
);
    localparam int G = R / 3;       // 几个组
    localparam int L = R % 3;       // 剩几行
    localparam int M = 2 * G + L;   // 下一层几行

    logic [M-1:0][W-1:0] next;

    for (genvar i = 0; i < G; i++) begin : g_group
        logic [W-1:0] x, y, z, carry;
        assign x           = rows[3*i];
        assign y           = rows[3*i+1];
        assign z           = rows[3*i+2];
        assign carry       = (x & y) | (x & z) | (y & z);
        assign next[2*i]   = x ^ y ^ z;
        assign next[2*i+1] = carry << 1;            // 进位的分量是两倍，往左挪一位
    end
    for (genvar i = 0; i < L; i++) begin : g_rest
        assign next[2*G+i] = rows[3*G+i];
    end

    if (M == 2) begin : g_done
        assign s = next[0];
        assign c = next[1];
    end else begin : g_more                         // 模块例化自己：行数越来越少，总会到 2
        csa_tree #(.R(M), .W(W)) u_next (.rows(next), .s(s), .c(c));
    end
endmodule
