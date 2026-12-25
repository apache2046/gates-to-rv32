// 工具：Verilator
// 现象：不认
// 说明：注释以 `verilator` 这个词开头，被当成给它的指令
// 改法：换个说法开头
module t;
    // verilator 不认这一句
    initial $display("PASS");
endmodule
