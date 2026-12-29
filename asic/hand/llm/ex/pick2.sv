// 练习 pick2：16 个请求里，编号最小的两个。a 是最小的，b 是第二小的，都是独热；
// 不够两个时，没有的那一个全是 0。
module pick2 (
    input  logic [15:0] req,
    output logic [15:0] a,
    output logic [15:0] b
);
    // TODO：这样写是对的，可是要在 1.5 ns 以内，工具做出来有一千多 µm²。
    // 换一个结构，做到 450 以下。
    always_comb begin
        int n;
        n = 0;
        a = '0;
        b = '0;
        for (int i = 0; i < 16; i++)
            if (req[i]) begin
                if (n == 0) a[i] = 1'b1;
                if (n == 1) b[i] = 1'b1;
                n = n + 1;
            end
    end
endmodule
