// 找：Internal Error|unexpected|duplicate|Duplicate|same name
// 意思：顶层模块有一个端口和它自己同名。单独检查这个模块时才会碰到，当子模块用没有事
// 办法：给模块或者端口换个名字
module t (input logic clk, output logic t);
    always_ff @(posedge clk) t <= ~t;
endmodule
