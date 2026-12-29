// 也是两两合并，但是每一块记的是最高的 1 在第几位；空的一块不去管它，只在最后看一次是不是全 0。（审稿时提的。）
module clz32 (
    input  logic [31:0] x,
    output logic [5:0]  n
);
    logic [15:0]      v1, p0;               // v：这一块里有没有 1；p：最高的 1 在这一块的第几位
    logic [7:0]       v2;
    logic [7:0][1:0]  p1;
    logic [3:0]       v3;
    logic [3:0][2:0]  p2;
    logic [1:0]       v4;
    logic [1:0][3:0]  p3;
    always_comb begin
        for (int i = 0; i < 16; i++) begin
            v1[i] = x[2*i+1] | x[2*i];
            p0[i] = x[2*i+1] | ~x[2*i];
        end
        for (int i = 0; i < 8; i++) begin
            v2[i] = v1[2*i+1] | v1[2*i];
            p1[i] = {v1[2*i+1] | ~v1[2*i], v1[2*i+1] ? p0[2*i+1] : p0[2*i]};
        end
        for (int i = 0; i < 4; i++) begin
            v3[i] = v2[2*i+1] | v2[2*i];
            p2[i] = {v2[2*i+1] | ~v2[2*i], v2[2*i+1] ? p1[2*i+1] : p1[2*i]};
        end
        for (int i = 0; i < 2; i++) begin
            v4[i] = v3[2*i+1] | v3[2*i];
            p3[i] = {v3[2*i+1] | ~v3[2*i], v3[2*i+1] ? p2[2*i+1] : p2[2*i]};
        end
        n = {~(v4[1] | v4[0]), ~{v4[1] | ~v4[0], v4[1] ? p3[1] : p3[0]}};
    end
endmodule
