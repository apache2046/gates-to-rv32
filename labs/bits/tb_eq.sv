// == 和 ===：y 是 x 的时候，两种比较各说什么；if 又会走哪一边
`timescale 1ns/1ps
module tb_eq;
    logic y;                            // 没有赋过值，是 x

    initial begin
        #1;
        $display("y = %b", y);
        $display("y ==  1'b1  得到 %b", y ==  1'b1);
        $display("y === 1'b1  得到 %b", y === 1'b1);
        $display("y === 1'bx  得到 %b", y === 1'bx);
        if (y == 1'b0) $display("if (y == 1'b0) 判错：抓到了错误");
        else           $display("if (y == 1'b0) 判错：没有发现问题");
        if (y !== 1'b1) $display("if (y !== 1'b1) 判错：抓到了错误");
        else            $display("if (y !== 1'b1) 判错：没有发现问题");
        $finish;
    end
endmodule
