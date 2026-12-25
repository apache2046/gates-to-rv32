// 找：multiple drivers
// 意思：同一个信号有两处在赋值
// 办法：合成一处
module t (input logic a, b, sel, output logic y);
    assign y = sel ? a : 1'b0;
    assign y = sel ? 1'b0 : b;
endmodule
