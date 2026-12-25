// @title 流操作符打包、拆开动态数组
module tb;
    `include "check.svh"
    logic [7:0]  b [];
    logic [31:0] w;
    initial begin
        b = new [4];
        {>>{b}} = 32'h1122_3344;                     // 拆成 4 个字节，高位在前
        `CHECK(b[0], 8'h11) `CHECK(b[3], 8'h44)
        w = {>>{b}};
        `CHECK(w, 32'h1122_3344)
        w = {<<8{b}};                                // 倒过来拼：小端
        `CHECK(w, 32'h4433_2211)
        `DONE
    end
endmodule
