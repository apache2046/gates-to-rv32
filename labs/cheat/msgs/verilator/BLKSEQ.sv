// 找：%Warning-BLKSEQ
// 意思：时序逻辑里用了 `=`
// 办法：改成 `<=`
module t (input logic clk, d, output logic q);
    always_ff @(posedge clk) q = d;
endmodule
