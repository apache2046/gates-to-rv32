// 另一个人写的模块，他也给自己的宏起名叫 DEPTH
`define DEPTH 4
module logger (output int lines);
    assign lines = `DEPTH;
endmodule
