// 找：sorry: constant selects in always_
// 意思：*无害*。`always_comb` 里只用到了一个信号的几位，它就改成整个信号一变就重算，会多算几次，结果不受影响
// 办法：不用管。`labs/common.mk` 把这一句过滤掉了
module t (input logic [31:0] insn, output logic is_load);
    always_comb is_load = (insn[6:0] == 7'b0000011);
endmodule
