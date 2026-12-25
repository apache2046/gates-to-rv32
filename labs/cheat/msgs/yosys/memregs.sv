// 找：Replacing memory .* with list of registers
// 意思：存储器拆成了一个个寄存器，做不成块 RAM
// 办法：多半是写口太多、或者一次赋值整个数组，见[[cheat_rtl#bad-ramrst|给存储器复位]]
module t (input logic clk, rst, input logic [3:0] a, input logic [7:0] d, output logic [7:0] q);
    logic [7:0] mem [16];
    always_comb begin
        for (int i = 0; i < 16; i++) mem[i] = 8'(i);
        q = mem[a];
    end
endmodule
