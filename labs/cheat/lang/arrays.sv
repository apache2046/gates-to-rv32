// 一维、二维、打包、不打包：声明成什么样，占多大，怎样取
`include "lang/show.svh"
module lang_arrays;
    logic [7:0]      one;                       // 一个字节
    logic [7:0]      mem  [4];                  // 4 个字节，每次取一个
    logic [7:0]      old  [0:3];                // 同上，老写法，[4] 就是 [0:3]
    logic [3:0][7:0] word;                      // 4 个字节排成一根 32 位的向量
    logic [7:0]      grid [2][3];               // 2 行 3 列，每格一个字节
    int sum;
    initial begin
        for (int i = 0; i < 4; i++) begin       // 数组要一个一个赋值；向量可以整根赋
            mem[i] = 8'(8'h10 + i);
            old[i] = mem[i];
        end
        word = 32'h4433_2211;
        for (int r = 0; r < 2; r++)
            for (int c = 0; c < 3; c++) grid[r][c] = 8'(16 * r + c);
        one = mem[2];

        `HEAD("占多少位：$bits 是总位数，$size 是（最外面那一维）有几个")
        `SHOWD($bits(one),   "logic [7:0] one")
        `SHOWD($bits(mem),   "logic [7:0] mem [4]：4 × 8")
        `SHOWD($size(mem),   "4 个元素")
        `SHOWD($bits(word),  "logic [3:0][7:0] word：也是 32 位")
        `SHOWD($size(word),  "4 个字节")
        `SHOWD($bits(grid),  "logic [7:0] grid [2][3]：2 × 3 × 8")
        `SHOWD($size(grid),  "2 行")
        `SHOWD($size(grid, 2), "第二维：3 列")

        `HEAD("取值：mem[i] = 10、11、12、13，word = 32'h4433_2211，grid[r][c] = 16r + c")
        `SHOWH(mem[2],       "不打包的，一次取一个元素")
        `SHOWH(mem[2][3:0],  "再取元素里的一段")
        `SHOWH(word[2],      "打包的，第一个下标挑的也是字节：第 2 个（从 0 数）")
        `SHOWH(word[2][3:0], "第 2 个字节的低 4 位")
        `SHOWH(word[2:1],    "相邻的两个字节，连成 16 位。注意：不是第 2 位到第 1 位")
        `SHOWH(word + 1,     "打包的就是一个 32 位数，可以整个参加运算；不打包的不行")
        `SHOWH(grid[1][2],   "第 1 行第 2 列")
        `SHOWH(old[3],       "[0:3] 和 [4] 用起来没有区别")
    end
endmodule
