`timescale 1ns/1ps
// 合并运算满足结合律吗？能交换次序吗？取值只有几十种，全部试一遍
module tb_assoc;
    // 一段写成 {g, p}。hi 是高的一段，lo 是紧挨着它的低的一段
    function automatic logic [1:0] merge(input logic [1:0] hi, input logic [1:0] lo);
        return {hi[1] | (hi[0] & lo[1]), hi[0] & lo[0]};
    endfunction

    logic [1:0] x, y, z;
    int         bad3 = 0, bad2 = 0;
    initial begin
        for (int i = 0; i < 64; i++) begin
            {x, y, z} = i[5:0];
            if (merge(merge(x, y), z) !== merge(x, merge(y, z))) bad3++;
        end
        for (int i = 0; i < 16; i++) begin
            {x, y} = i[3:0];
            if (merge(x, y) !== merge(y, x)) bad2++;
        end
        $display("先合哪两段都一样吗？64 种里有 %0d 种不一样", bad3);
        $display("左右可以对调吗？    16 种里有 %0d 种不一样", bad2);
        if (bad3 != 0) $fatal(1, "FAIL  assoc：结合律不成立");
        $display("PASS  assoc：结合律成立，次序不能换");
        $finish;
    end
endmodule
