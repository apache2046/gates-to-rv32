// 从最高位往下，每一位三个数投票。票数少的那一个已经知道是偏大还是偏小，后面它一直投同样的票。
module med3 (
    input  logic [7:0] a, b, c,
    output logic [7:0] m
);
    logic [2:0] big, small;
    always_comb begin
        big   = '0;
        small = '0;
        for (int i = 7; i >= 0; i--) begin
            logic [2:0] v;
            v     = ({a[i], b[i], c[i]} | big) & ~small;
            m[i]  = (v[0] & v[1]) | (v[1] & v[2]) | (v[0] & v[2]);
            big   = big | (v & {3{~m[i]}});
            small = small | (~v & {3{m[i]}});
        end
    end
endmodule
